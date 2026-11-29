"""
Badge Service — "Terverifikasi Siap Ekspor" (tanpa blockchain).

Integritas: payload_json kanonik (kunci terurut, tanpa spasi) → SHA-256 (payload_hash),
lalu HMAC-SHA256 dengan BADGE_SIGNING_KEY (signature). Verifikasi publik menghitung ulang
keduanya dan membandingkan kolom ringkas (hs_code, readiness_score) dengan payload,
sehingga perubahan satu field di DB langsung terdeteksi.

Syarat terbit (semua wajib):
  1. Skor kesiapan dokumen ≥ BADGE_MIN_READINESS (default 70)
  2. HS Code terverifikasi (analisis tidak butuh review manusia, atau cocok dengan HS produk)
  3. Audit kemasan tanpa temuan kritis
"""
import hashlib
import hmac
import io
import json
import logging
import os
import re
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from app.config.db_config import execute_query

logger = logging.getLogger(__name__)

BADGE_VALID_DAYS = int(os.getenv("BADGE_VALID_DAYS", "180"))


def min_readiness() -> int:
    return int(os.getenv("BADGE_MIN_READINESS", "70"))


def _signing_key() -> bytes:
    return os.getenv("BADGE_SIGNING_KEY", "").encode()


def canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def payload_hash(payload: dict) -> str:
    return hashlib.sha256(canonical(payload).encode()).hexdigest()


def sign(digest: str) -> str:
    return hmac.new(_signing_key(), digest.encode(), hashlib.sha256).hexdigest()


def _latest_analysis(user_id: str, analysis_id: Optional[str]) -> Optional[dict]:
    if analysis_id:
        rows = execute_query("SELECT * FROM vision_analyses WHERE id = %s AND user_id = %s AND kind = 'analysis'",
                             (analysis_id, user_id), fetch=True)
    else:
        rows = execute_query("SELECT * FROM vision_analyses WHERE user_id = %s AND kind = 'analysis' "
                             "ORDER BY created_at DESC LIMIT 1", (user_id,), fetch=True)
    return dict(rows[0]) if rows else None


def check_requirements(product: dict, analysis: Optional[dict], readiness: dict) -> List[str]:
    unmet = []
    score = readiness.get("document_score", 0)
    if score < min_readiness():
        missing = ", ".join((readiness.get("missing") or [])[:5])
        unmet.append(f"Skor kesiapan dokumen {score} < {min_readiness()}. Lengkapi: {missing}")
    if not analysis:
        unmet.append("Belum ada analisis foto/kemasan. Jalankan 'Foto Produk' terlebih dahulu.")
        return unmet
    a_hs = re.sub(r"\D", "", analysis.get("hs_code") or "")[:4]
    p_hs = re.sub(r"\D", "", product.get("hs_code") or "")[:4]
    if analysis.get("needs_human_review") and not (a_hs and a_hs == p_hs):
        unmet.append("HS Code belum terverifikasi (keyakinan rendah dan tidak cocok dengan HS produk).")
    if (analysis.get("critical_findings") or 0) > 0:
        unmet.append(f"Audit kemasan masih punya {analysis['critical_findings']} temuan kritis.")
    return unmet


def issue_badge(user_id: str, product: dict, destination: str, owned_documents: List[str],
                analysis_id: Optional[str] = None) -> dict:
    if not _signing_key():
        return {"issued": False, "unmet": ["Server belum dikonfigurasi (BADGE_SIGNING_KEY kosong)."]}
    from app.services.export_agent import tool_score_readiness
    analysis = _latest_analysis(user_id, analysis_id)
    readiness = tool_score_readiness(product["name"], destination, owned_documents)
    unmet = check_requirements(product, analysis, readiness)
    if unmet:
        return {"issued": False, "unmet": unmet, "readiness": readiness}

    now = datetime.now(timezone.utc).replace(microsecond=0)
    payload = {
        "product_id": str(product["id"]), "product_name": product["name"], "seller_id": user_id,
        "hs_code": analysis.get("hs_code") or product.get("hs_code"),
        "readiness_score": int(readiness["document_score"]), "destination": destination,
        "audit_summary": {"analysis_id": str(analysis["id"]), "compliance_score": analysis.get("compliance_score"),
                          "critical_findings": analysis.get("critical_findings") or 0},
        "issued_at": now.isoformat(), "expires_at": (now + timedelta(days=BADGE_VALID_DAYS)).isoformat(),
    }
    digest = payload_hash(payload)
    rows = execute_query(
        """INSERT INTO verification_badges (product_id, seller_id, readiness_score, hs_code, packaging_audit_id,
               payload_json, payload_hash, signature, issued_at, expires_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
        (payload["product_id"], user_id, payload["readiness_score"], payload["hs_code"], str(analysis["id"]),
         canonical(payload), digest, sign(digest), payload["issued_at"], payload["expires_at"]), fetch=True)
    from app.services.journey_service import record_step
    record_step(user_id, "badge", "selesai", result_ref=str(rows[0]["id"]),
                result={"badge_id": str(rows[0]["id"])}, product_id=payload["product_id"])
    return {"issued": True, "badge_id": str(rows[0]["id"]), "payload": payload, "payload_hash": digest}


def verify_badge(badge_id: str) -> dict:
    try:
        rows = execute_query("SELECT * FROM verification_badges WHERE id = %s", (badge_id,), fetch=True)
    except Exception:
        rows = []
    if not rows:
        return {"status": "tidak_ditemukan", "valid": False}
    b = dict(rows[0])
    payload = b["payload_json"] if isinstance(b["payload_json"], dict) else json.loads(b["payload_json"])
    digest = payload_hash(payload)
    checks = {
        "hash_cocok": hmac.compare_digest(digest, b["payload_hash"]),
        "tanda_tangan_cocok": bool(_signing_key()) and hmac.compare_digest(sign(b["payload_hash"]), b["signature"] or ""),
        "kolom_konsisten": (str(b.get("hs_code")) == str(payload.get("hs_code"))
                            and int(b.get("readiness_score") or -1) == int(payload.get("readiness_score") or -2)
                            and str(b["product_id"]) == payload.get("product_id")),
    }
    expired = b["expires_at"] < datetime.now(timezone.utc)
    if not all(checks.values()):
        status = "dimodifikasi"
    elif b["revoked"]:
        status = "dicabut"
    elif expired:
        status = "kedaluwarsa"
    else:
        status = "valid"
    return {"status": status, "valid": status == "valid", "checks": checks, "badge_id": str(b["id"]),
            "summary": {k: payload.get(k) for k in ("product_name", "hs_code", "readiness_score", "destination")},
            "audit_summary": payload.get("audit_summary"), "issued_at": payload.get("issued_at"),
            "expires_at": payload.get("expires_at"), "payload_hash": b["payload_hash"],
            "revoked_reason": b.get("revoked_reason")}


def revoke_badge(badge_id: str, seller_id: str, reason: str) -> bool:
    rows = execute_query("UPDATE verification_badges SET revoked = TRUE, revoked_reason = %s "
                         "WHERE id = %s AND seller_id = %s RETURNING id", (reason, badge_id, seller_id), fetch=True)
    return bool(rows)


def active_badges_for_products(product_ids: List[str]) -> dict:
    """{product_id: badge_id} untuk badge terbaru yang belum dicabut/kedaluwarsa."""
    if not product_ids:
        return {}
    rows = execute_query(
        """SELECT DISTINCT ON (product_id) product_id, id FROM verification_badges
           WHERE product_id = ANY(%s::uuid[]) AND NOT revoked AND expires_at > NOW()
           ORDER BY product_id, issued_at DESC""", (product_ids,), fetch=True)
    return {str(r["product_id"]): str(r["id"]) for r in rows or []}


def qr_png(badge_id: str) -> bytes:
    import qrcode
    base = (os.getenv("FRONTEND_BASE_URL") or "https://nusantaraexportai.id").rstrip("/")
    img = qrcode.make(f"{base}/verifikasi/{badge_id}", box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
