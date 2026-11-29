"""
Notifikasi WhatsApp opt-in (RFQ baru, buyer cocok, pengingat journey).

Hanya dikirim bila users.wa_opt_in = TRUE dan wa_phone terisi.
Batas frekuensi: WA_NOTIFY_MAX_PER_DAY (default 3) per pengguna per 24 jam.
Setiap percobaan dicatat di wa_notifications (sent/failed/skipped).
"""
import logging
import os

from app.config.db_config import execute_query

logger = logging.getLogger(__name__)


def max_per_day() -> int:
    return int(os.getenv("WA_NOTIFY_MAX_PER_DAY", "3"))


def _log(user_id, kind, ref_id, status, detail=""):
    execute_query("INSERT INTO wa_notifications (user_id, kind, ref_id, status, detail) VALUES (%s,%s,%s,%s,%s)",
                  (user_id, kind, ref_id, status, detail[:300]))


def notify(user_id: str, kind: str, text: str, ref_id: str = "") -> str:
    """Return 'sent' | 'skipped:<alasan>' | 'failed'. Tidak pernah raise."""
    try:
        rows = execute_query("SELECT wa_phone, wa_opt_in FROM users WHERE id = %s", (user_id,), fetch=True)
        if not rows or not rows[0]["wa_opt_in"] or not rows[0]["wa_phone"]:
            return "skipped:not_opted_in"
        if ref_id and execute_query("SELECT 1 FROM wa_notifications WHERE user_id=%s AND kind=%s AND ref_id=%s "
                                    "AND status='sent' LIMIT 1", (user_id, kind, ref_id), fetch=True):
            return "skipped:already_sent"
        sent_today = execute_query("SELECT COUNT(*) AS n FROM wa_notifications WHERE user_id=%s AND status='sent' "
                                   "AND created_at > NOW() - interval '24 hours'", (user_id,), fetch=True)
        if sent_today and int(sent_today[0]["n"]) >= max_per_day():
            _log(user_id, kind, ref_id, "skipped", "rate_limit")
            return "skipped:rate_limit"
        from app.services.fonnte_service import send_whatsapp_message_sync
        send_whatsapp_message_sync(rows[0]["wa_phone"], text + "\n\n_Balas STOP-NOTIF di aplikasi untuk berhenti._")
        _log(user_id, kind, ref_id, "sent")
        return "sent"
    except Exception as e:
        logger.warning(f"Notifikasi WA gagal ({kind}): {e}")
        try:
            _log(user_id, kind, ref_id, "failed", str(e))
        except Exception:
            pass
        return "failed"


def notify_new_rfq(rfq: dict):
    if not rfq.get("seller_id"):
        return
    notify(rfq["seller_id"], "rfq_new",
           f"📩 *RFQ baru* dari {rfq.get('buyer_name')} untuk {rfq.get('product_name')}: "
           f"{rfq.get('quantity'):g} {rfq.get('quantity_unit')}"
           f"{', target USD ' + str(rfq['target_price_usd']) if rfq.get('target_price_usd') else ''}.\n"
           "Buka nusantaraexportai.id/rfq untuk membalas (ada draf AI).", ref_id=rfq["id"])


def notify_top_buyer(seller_id: str, product: dict, match: dict) -> str:
    reasons = "\n".join(f"• {r}" for r in match["reasons"][:3])
    return notify(seller_id, "match_found",
                  f"🤝 *Pembeli cocok* untuk {product['name']}: {match['buyer']['company_name']} "
                  f"({match['buyer']['country']}), skor {match['score']}/100.\n{reasons}",
                  ref_id=f"{product['id']}:{match['buyer']['id']}")
