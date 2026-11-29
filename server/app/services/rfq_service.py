"""
RFQ Service — permintaan penawaran buyer → UMKM, percakapan, dan draf balasan AI.

Draf balasan memakai ulang Nego Coach (nego_service): benchmark harga pasar + counter-offer,
lalu LLM menulis 3 varian email (tegas / ramah / kompromi). Draf disimpan is_ai_draft=TRUE,
sent=FALSE dan TIDAK PERNAH terkirim otomatis — UMKM harus menyetujui/menyunting lalu mengirim.
"""
import json
import logging
import re
from typing import Optional

from app.config.db_config import execute_query
from app.services import nego_service as nego

logger = logging.getLogger(__name__)

RFQ_COLUMNS = """r.id, r.buyer_id, r.product_id, r.quantity, r.quantity_unit, r.target_price_usd,
    r.destination_country, r.incoterm, r.message, r.status, r.created_at, r.updated_at,
    p.name AS product_name, p.hs_code, p.price_usd AS list_price_usd, p.user_id AS seller_id,
    p.seller_name, b.full_name AS buyer_name"""
RFQ_FROM = """FROM rfq r JOIN marketplace_products p ON p.id = r.product_id
    JOIN users b ON b.id = r.buyer_id"""


def _clean(row: dict) -> dict:
    out = {}
    for k, v in dict(row).items():
        out[k] = float(v) if k in ("quantity", "target_price_usd", "list_price_usd") and v is not None else (
            str(v) if k.endswith("_id") or k == "id" or k.endswith("_at") else v)
    return out


def get_product(product_id: str) -> Optional[dict]:
    rows = execute_query("SELECT id, user_id, name, hs_code, price_usd, status FROM marketplace_products WHERE id = %s",
                         (product_id,), fetch=True)
    return dict(rows[0]) if rows else None


def create_rfq(buyer_id: str, data: dict) -> dict:
    rows = execute_query(
        """INSERT INTO rfq (buyer_id, product_id, quantity, quantity_unit, target_price_usd,
               destination_country, incoterm, message)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
        (buyer_id, data["product_id"], data["quantity"], data.get("quantity_unit") or "kg",
         data.get("target_price_usd"), data.get("destination_country"), data.get("incoterm"), data.get("message")),
        fetch=True)
    rfq_id = str(rows[0]["id"])
    if data.get("message"):
        add_message(rfq_id, buyer_id, data["message"])
    return get_rfq(rfq_id)


def get_rfq(rfq_id: str) -> Optional[dict]:
    rows = execute_query(f"SELECT {RFQ_COLUMNS} {RFQ_FROM} WHERE r.id = %s", (rfq_id,), fetch=True)
    return _clean(rows[0]) if rows else None


def list_for_buyer(buyer_id: str) -> list:
    rows = execute_query(f"SELECT {RFQ_COLUMNS} {RFQ_FROM} WHERE r.buyer_id = %s ORDER BY r.created_at DESC",
                         (buyer_id,), fetch=True)
    return [_clean(r) for r in rows or []]


def list_for_seller(seller_id: str) -> list:
    rows = execute_query(f"SELECT {RFQ_COLUMNS} {RFQ_FROM} WHERE p.user_id = %s ORDER BY r.created_at DESC",
                         (seller_id,), fetch=True)
    return [_clean(r) for r in rows or []]


def can_access(rfq: dict, user: dict) -> bool:
    uid = str(user.get("id"))
    return uid in (rfq["buyer_id"], rfq.get("seller_id")) or user.get("role") == "admin"


def list_messages(rfq_id: str, viewer_id: str) -> list:
    """Draf AI yang belum dikirim hanya terlihat oleh pembuatnya."""
    rows = execute_query(
        """SELECT m.id, m.sender_id, u.full_name AS sender_name, m.body, m.is_ai_draft, m.sent, m.created_at
           FROM rfq_messages m JOIN users u ON u.id = m.sender_id
           WHERE m.rfq_id = %s AND (m.sent OR m.sender_id = %s) ORDER BY m.created_at""",
        (rfq_id, viewer_id), fetch=True)
    return [_clean(r) for r in rows or []]


def add_message(rfq_id: str, sender_id: str, body: str, is_ai_draft: bool = False, sent: bool = True) -> dict:
    rows = execute_query(
        """INSERT INTO rfq_messages (rfq_id, sender_id, body, is_ai_draft, sent)
           VALUES (%s,%s,%s,%s,%s) RETURNING id, sender_id, body, is_ai_draft, sent, created_at""",
        (rfq_id, sender_id, body, is_ai_draft, sent), fetch=True)
    execute_query("UPDATE rfq SET updated_at = NOW() WHERE id = %s", (rfq_id,))
    return _clean(rows[0])


def send_draft(rfq_id: str, message_id: str, sender_id: str, body: Optional[str]) -> Optional[dict]:
    """Kirim draf (opsional setelah disunting) — satu-satunya cara draf AI sampai ke buyer."""
    rows = execute_query(
        """UPDATE rfq_messages SET sent = TRUE, body = COALESCE(%s, body), created_at = NOW()
           WHERE id = %s AND rfq_id = %s AND sender_id = %s AND sent = FALSE
           RETURNING id, sender_id, body, is_ai_draft, sent, created_at""",
        (body, message_id, rfq_id, sender_id), fetch=True)
    if not rows:
        return None
    execute_query("UPDATE rfq SET status = CASE WHEN status = 'open' THEN 'replied' ELSE status END, "
                  "updated_at = NOW() WHERE id = %s", (rfq_id,))
    return _clean(rows[0])


def set_status(rfq_id: str, status: str):
    execute_query("UPDATE rfq SET status = %s, updated_at = NOW() WHERE id = %s", (status, rfq_id))


# ── Draf balasan AI ───────────────────────────────────────────────────────────
def _kg(quantity: float, unit: str) -> float:
    return quantity * 1000 if (unit or "").lower() in ("ton", "t", "mt") else quantity


def generate_ai_draft(rfq: dict) -> dict:
    """3 varian balasan berbahasa Inggris + alasan, memakai benchmark Nego Coach."""
    commodity = rfq["product_name"]
    dest = rfq.get("destination_country") or "buyer country"
    incoterm = rfq.get("incoterm") or "FOB"
    qty_kg = _kg(rfq["quantity"], rfq.get("quantity_unit"))
    offer = rfq.get("target_price_usd") or rfq.get("list_price_usd") or 0
    list_price = rfq.get("list_price_usd")

    benchmark = nego.get_commodity_benchmark(commodity, dest, incoterm) or nego.get_fallback_benchmark(commodity)
    counter = nego.calculate_counter_offer(commodity, offer, qty_kg, dest, incoterm, benchmark) if offer else {}
    counter_price = counter.get("counter_price") or list_price or benchmark.get("price_avg")

    facts = {
        "product": commodity, "hs_code": rfq.get("hs_code"), "buyer": rfq.get("buyer_name"),
        "quantity": f"{rfq['quantity']:g} {rfq.get('quantity_unit') or 'kg'}", "destination": dest,
        "incoterm": incoterm, "buyer_target_price_usd": rfq.get("target_price_usd"),
        "our_list_price_usd": list_price, "suggested_counter_usd": counter_price,
        "walk_away_usd": counter.get("walk_away_price"),
        "market_benchmark": {k: benchmark.get(k) for k in ("price_min", "price_avg", "price_max", "source_note")},
        "buyer_message": rfq.get("message"),
    }
    prompt = (
        "You are helping an Indonesian MSE exporter reply to a buyer's request for quotation.\n"
        f"Facts (use ONLY these numbers): {json.dumps(facts, ensure_ascii=False, default=str)}\n"
        "Write 3 reply emails in English, each under 150 words, signed '[Your Name]':\n"
        "- tegas: firm, holds our price close to list/counter price\n"
        "- ramah: warm, relationship-first, small flexibility\n"
        "- kompromi: meets halfway between buyer target and our counter, with a condition (volume/payment)\n"
        'Return JSON: {"variants":[{"style":"tegas|ramah|kompromi","price_usd":number,"body":"...",'
        '"reason":"one sentence in Indonesian why this works"}]}'
    )
    raw = nego._call_gemini(prompt, max_tokens=1800, json_mode=True)
    variants = []
    if raw:
        try:
            raw = re.sub(r"```(?:json)?\s*|\s*```", "", raw).strip()
            variants = [v for v in json.loads(raw).get("variants", []) if v.get("body")][:3]
        except Exception as e:
            logger.warning(f"AI draft parse failed: {e}")
    source = "ai"
    if not variants:
        source = "template"
        mid = round(((offer or counter_price) + counter_price) / 2, 2) if counter_price else None
        base = f"Dear {rfq.get('buyer_name') or '[Buyer Name]'},\n\nThank you for your request for {facts['quantity']} of {commodity}."
        variants = [
            {"style": "tegas", "price_usd": counter_price, "reason": "Menjaga harga sesuai benchmark pasar.",
             "body": f"{base} Our price is USD {counter_price}/kg {incoterm}, in line with current market levels. "
                     "We can confirm availability and share samples.\n\nBest regards,\n[Your Name]"},
            {"style": "ramah", "price_usd": counter_price, "reason": "Membangun hubungan jangka panjang.",
             "body": f"{base} We would love to work with you. We can offer USD {counter_price}/kg {incoterm} "
                     "and are happy to discuss terms on a call.\n\nWarm regards,\n[Your Name]"},
            {"style": "kompromi", "price_usd": mid, "reason": "Bertemu di tengah dengan syarat volume.",
             "body": f"{base} For a first order we can meet you at USD {mid}/kg {incoterm} with 30% advance payment.\n\n"
                     "Best regards,\n[Your Name]"},
        ]
    return {"variants": variants, "facts": facts, "source": source}
