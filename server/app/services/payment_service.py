"""
Payment Service — Midtrans Snap (SANDBOX) untuk langganan.

Alur: checkout → snap token (popup Midtrans) → webhook notifikasi → verifikasi signature
→ aktivasi paket 30 hari HANYA saat settlement/capture(accept), tepat SEKALI (idempoten).

Keamanan:
  - signature_key = SHA512(order_id + status_code + gross_amount + MIDTRANS_SERVER_KEY), dibandingkan constant-time.
  - Notifikasi dengan signature salah dicatat (payment_events) lalu ditolak.
  - Tidak ada data kartu yang disimpan; pembayaran terjadi di halaman Midtrans.
  - Escrow buyer↔UMKM TIDAK termasuk (butuh perizinan; roadmap).
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import requests

from app.config.db_config import execute_query

logger = logging.getLogger(__name__)

SUCCESS_STATUSES = {"settlement", "capture"}
FAIL_STATUSES = {"deny", "cancel", "expire", "failure"}


def _server_key() -> str:
    return os.getenv("MIDTRANS_SERVER_KEY", "").strip()


def is_production() -> bool:
    return os.getenv("MIDTRANS_IS_PRODUCTION", "false").lower() == "true"


def configured() -> bool:
    return bool(_server_key())


def snap_url() -> str:
    return ("https://app.midtrans.com" if is_production() else "https://app.sandbox.midtrans.com") + "/snap/v1/transactions"


def expected_signature(order_id: str, status_code: str, gross_amount: str) -> str:
    return hashlib.sha512(f"{order_id}{status_code}{gross_amount}{_server_key()}".encode()).hexdigest()


def create_checkout(user: dict, tier: str, amount: int) -> dict:
    order_id = f"NEA-{tier[:3].upper()}-{uuid.uuid4().hex[:12]}"
    body = {
        "transaction_details": {"order_id": order_id, "gross_amount": amount},
        "item_details": [{"id": f"plan-{tier}", "price": amount, "quantity": 1,
                          "name": f"Langganan NusantaraExport.AI {tier.title()} (30 hari)"}],
        "customer_details": {"first_name": (user.get("full_name") or "UMKM")[:50], "email": user.get("email")},
    }
    auth = base64.b64encode(f"{_server_key()}:".encode()).decode()
    resp = requests.post(snap_url(), json=body, timeout=20,
                         headers={"Authorization": f"Basic {auth}", "Accept": "application/json"})
    if resp.status_code >= 400:
        logger.warning(f"Midtrans Snap error {resp.status_code}: {resp.text[:200]}")
        raise RuntimeError("Gagal membuat transaksi Midtrans.")
    data = resp.json()
    execute_query("INSERT INTO payment_transactions (order_id, user_id, tier, gross_amount, snap_token) "
                  "VALUES (%s,%s,%s,%s,%s)", (order_id, str(user["id"]), tier, amount, data.get("token")))
    return {"order_id": order_id, "snap_token": data.get("token"), "redirect_url": data.get("redirect_url"),
            "sandbox": not is_production()}


def handle_notification(payload: dict) -> dict:
    """Proses webhook Midtrans. Return {"ok": bool, "action": str}. Idempoten."""
    order_id = str(payload.get("order_id", ""))
    status_code = str(payload.get("status_code", ""))
    gross = str(payload.get("gross_amount", ""))
    sig = str(payload.get("signature_key", ""))
    valid = bool(_server_key()) and hmac.compare_digest(expected_signature(order_id, status_code, gross), sig)
    tx_status = str(payload.get("transaction_status", ""))
    fraud = str(payload.get("fraud_status", "") or "")
    execute_query("INSERT INTO payment_events (order_id, transaction_status, fraud_status, signature_valid, payload_json) "
                  "VALUES (%s,%s,%s,%s,%s)", (order_id, tx_status, fraud, valid,
                                              json.dumps(payload, ensure_ascii=False, default=str)))
    if not valid:
        return {"ok": False, "action": "invalid_signature"}

    rows = execute_query("SELECT * FROM payment_transactions WHERE order_id = %s", (order_id,), fetch=True)
    if not rows:
        return {"ok": False, "action": "unknown_order"}
    tx = dict(rows[0])
    # Nominal harus sama dengan yang kita buat (cegah manipulasi jumlah)
    try:
        if int(float(gross)) != int(tx["gross_amount"]):
            return {"ok": False, "action": "amount_mismatch"}
    except ValueError:
        return {"ok": False, "action": "amount_mismatch"}

    success = tx_status in SUCCESS_STATUSES and (tx_status != "capture" or fraud in ("", "accept"))
    if success:
        # UPDATE ... WHERE activated_at IS NULL → hanya satu notifikasi yang bisa mengaktifkan paket
        claimed = execute_query(
            "UPDATE payment_transactions SET status = %s, activated_at = NOW(), updated_at = NOW() "
            "WHERE order_id = %s AND activated_at IS NULL RETURNING user_id, tier", (tx_status, order_id), fetch=True)
        if not claimed:
            return {"ok": True, "action": "already_activated"}
        expires = datetime.now(timezone.utc) + timedelta(days=30)
        execute_query("UPDATE users SET subscription_tier = %s, subscription_expires_at = %s, updated_at = NOW() "
                      "WHERE id = %s", (claimed[0]["tier"], expires, str(claimed[0]["user_id"])))
        logger.info(f"Paket {claimed[0]['tier']} aktif untuk user {claimed[0]['user_id']} (order {order_id})")
        return {"ok": True, "action": "activated", "tier": claimed[0]["tier"]}

    if tx["activated_at"] is None:
        new_status = tx_status if tx_status in FAIL_STATUSES | {"pending", "refund"} else tx["status"]
        execute_query("UPDATE payment_transactions SET status = %s, updated_at = NOW() WHERE order_id = %s",
                      (new_status, order_id))
    return {"ok": True, "action": f"status_{tx_status or 'unknown'}"}


def get_order(order_id: str, user_id: str) -> Optional[dict]:
    rows = execute_query("SELECT order_id, tier, gross_amount, status, activated_at, created_at "
                         "FROM payment_transactions WHERE order_id = %s AND user_id = %s", (order_id, user_id), fetch=True)
    if not rows:
        return None
    d = dict(rows[0])
    return {**d, "activated_at": str(d["activated_at"]) if d["activated_at"] else None, "created_at": str(d["created_at"])}
