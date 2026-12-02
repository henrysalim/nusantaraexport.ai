"""
Export Journey — jalur ekspor tersimpan per produk dengan SATU langkah berikutnya yang selalu jelas.

Urutan baku: profil_produk → hs_code → kesiapan → kemasan_label → dokumen → badge
             → cari_pembeli → negosiasi → pengiriman → pasca_ekspor

Status tiap langkah dihitung otomatis dari data (hasil fitur yang tercatat lewat record_step(),
badge, RFQ, dokumen), dengan prasyarat: langkah yang prasyaratnya belum selesai → 'terblokir'
beserta cara membukanya. next_best_action() memilih satu langkah + alasan "karena…".
Fitur lain cukup memanggil record_step(user_id, step_key, ...) — tidak ada logika duplikat.
"""
import json
import logging
import os
from typing import Optional

from app.config.db_config import execute_query
from app.services.mock_data import COUNTRY_NAMES

logger = logging.getLogger(__name__)

READINESS_PASS = int(os.getenv("BADGE_MIN_READINESS", "70"))

STEPS = [
    {"key": "profil_produk", "title": "Profil produk & negara tujuan", "minutes": 2, "link": "/perjalanan", "requires": []},
    {"key": "hs_code", "title": "Tentukan HS Code", "minutes": 3, "link": "/demo?tab=photo", "requires": ["profil_produk"]},
    {"key": "kesiapan", "title": "Cek kesiapan dokumen", "minutes": 5, "link": "/demo?tab=agent", "requires": ["hs_code"]},
    {"key": "kemasan_label", "title": "Kemasan & label sesuai negara tujuan", "minutes": 10, "link": "/demo?tab=photo", "requires": ["hs_code"]},
    {"key": "dokumen", "title": "Buat dokumen ekspor (invoice, packing list)", "minutes": 15, "link": "/demo?tab=docs", "requires": ["hs_code"]},
    {"key": "badge", "title": "Terbitkan Badge Terverifikasi", "minutes": 2, "link": "/rfq", "requires": ["kesiapan", "kemasan_label"]},
    {"key": "cari_pembeli", "title": "Temukan pembeli", "minutes": 5, "link": "/rfq", "requires": ["profil_produk"]},
    {"key": "negosiasi", "title": "Balas & negosiasi penawaran", "minutes": 10, "link": "/rfq", "requires": ["cari_pembeli"]},
    {"key": "pengiriman", "title": "Pengiriman barang", "minutes": 60, "link": "/perjalanan", "requires": ["negosiasi", "dokumen"]},
    {"key": "pasca_ekspor", "title": "Pasca-ekspor (pembayaran, klaim, repeat order)", "minutes": 10, "link": "/demo?tab=postexport", "requires": ["pengiriman"]},
]
STEP_KEYS = [s["key"] for s in STEPS]
_BY_KEY = {s["key"]: s for s in STEPS}

WHY = {
    "profil_produk": "semua pengecekan berikutnya butuh nama produk dan negara tujuan",
    "hs_code": "HS Code menentukan tarif, dokumen wajib, dan aturan karantina",
    "kesiapan": "Anda perlu tahu dokumen mana yang masih kurang sebelum mengirim barang",
    "kemasan_label": "barang bisa ditahan di negara tujuan bila label tidak sesuai aturan",
    "dokumen": "invoice dan packing list wajib untuk PEB dan pembeli",
    "badge": "badge membuat pembeli lebih percaya dan produk Anda tampil sebagai terverifikasi",
    "cari_pembeli": "produk perlu terlihat oleh pembeli yang cocok agar ada permintaan penawaran",
    "negosiasi": "ada permintaan penawaran yang menunggu balasan Anda",
    "pengiriman": "kesepakatan sudah ada; konfirmasi pengiriman agar langkah pasca-ekspor terbuka",
    "pasca_ekspor": "pastikan pembayaran diterima dan siapkan pesanan berikutnya",
}
UNLOCK = {
    "profil_produk": "Isi nama produk dan negara tujuan.",
    "hs_code": "Tentukan HS Code lewat Foto Produk atau Export Agent.",
    "kesiapan": f"Jalankan Export Agent dan lengkapi dokumen hingga skor ≥ {READINESS_PASS}.",
    "kemasan_label": "Audit kemasan sampai tidak ada temuan kritis (Foto Produk → konsep kemasan ideal).",
    "dokumen": "Buat invoice atau packing list di menu Buat Dokumen.",
    "cari_pembeli": "Tampilkan produk di Marketplace agar bisa ditemukan pembeli.",
    "negosiasi": "Tunggu atau balas permintaan penawaran (RFQ) dari pembeli.",
    "pengiriman": "Konfirmasi pengiriman setelah kesepakatan.",
}


# ── Persistence ──────────────────────────────────────────────────────────────
def create_journey(user_id: str, product_name: str, destination: str, product_id: Optional[str] = None) -> dict:
    rows = execute_query(
        "INSERT INTO export_journeys (user_id, product_id, product_name, destination_country) "
        "VALUES (%s,%s,%s,%s) RETURNING id", (user_id, product_id, product_name.strip(), destination.lower()), fetch=True)
    jid = str(rows[0]["id"])
    for k in STEP_KEYS:
        execute_query("INSERT INTO journey_steps (journey_id, step_key) VALUES (%s,%s) ON CONFLICT DO NOTHING", (jid, k))
    record_step_for_journey(jid, "profil_produk", "selesai", result={"product": product_name, "destination": destination})
    return get_journey(jid, user_id)


def _journey_row(jid: str, user_id: str) -> Optional[dict]:
    rows = execute_query("SELECT * FROM export_journeys WHERE id = %s AND user_id = %s", (jid, user_id), fetch=True)
    return dict(rows[0]) if rows else None


def record_step_for_journey(jid: str, step_key: str, status: str = "selesai", result_ref: Optional[str] = None,
                            result: Optional[dict] = None):
    if step_key not in _BY_KEY:
        return
    execute_query(
        """INSERT INTO journey_steps (journey_id, step_key, status, result_ref, result_json, completed_at, updated_at)
           VALUES (%s,%s,%s,%s,%s, CASE WHEN %s = 'selesai' THEN NOW() END, NOW())
           ON CONFLICT (journey_id, step_key) DO UPDATE SET status = EXCLUDED.status,
             result_ref = COALESCE(EXCLUDED.result_ref, journey_steps.result_ref),
             result_json = COALESCE(EXCLUDED.result_json, journey_steps.result_json),
             completed_at = CASE WHEN EXCLUDED.status = 'selesai'
                                 THEN COALESCE(journey_steps.completed_at, NOW()) ELSE NULL END,
             updated_at = NOW()""",
        (jid, step_key, status, result_ref, json.dumps(result, default=str) if result else None, status))
    execute_query("UPDATE export_journeys SET last_activity_at = NOW() WHERE id = %s", (jid,))


def _active_journey_ids(user_id: str, product_name: Optional[str] = None, product_id: Optional[str] = None) -> list:
    """Journey aktif yang cocok (produk sama bila diketahui), fallback ke journey aktif terbaru."""
    rows = execute_query("SELECT id, product_id, product_name FROM export_journeys WHERE user_id = %s "
                         "AND status = 'active' ORDER BY last_activity_at DESC", (user_id,), fetch=True) or []
    if not rows:
        return []
    if product_id:
        hit = [str(r["id"]) for r in rows if r["product_id"] and str(r["product_id"]) == str(product_id)]
        if hit:
            return hit
    if product_name:
        words = {w for w in product_name.lower().split() if len(w) > 2}
        hit = [str(r["id"]) for r in rows if words & set(r["product_name"].lower().split())]
        if hit:
            return hit[:1]
    return [str(rows[0]["id"])]


def record_step(user_id: Optional[str], step_key: str, status: str = "selesai", result_ref: Optional[str] = None,
                result: Optional[dict] = None, product_name: Optional[str] = None, product_id: Optional[str] = None):
    """Dipanggil fitur lain setelah selesai. Tidak pernah raise (journey tidak boleh merusak fitur)."""
    if not user_id:
        return
    try:
        for jid in _active_journey_ids(str(user_id), product_name, product_id):
            record_step_for_journey(jid, step_key, status, result_ref, result)
    except Exception as e:
        logger.warning(f"journey record_step {step_key} gagal (non-kritis): {e}")


# ── Perhitungan status & langkah berikutnya ─────────────────────────────────
def _derived(journey: dict, stored: dict) -> dict:
    """Status dari data nyata di luar journey_steps (badge, RFQ, dokumen, produk)."""
    d = {}
    pid = journey.get("product_id")
    uid = str(journey["user_id"])
    if pid:
        if execute_query("SELECT 1 FROM verification_badges WHERE product_id = %s AND NOT revoked "
                         "AND expires_at > NOW() LIMIT 1", (pid,), fetch=True):
            d["badge"] = ("selesai", None)
        rfqs = execute_query("SELECT r.id, EXISTS (SELECT 1 FROM rfq_messages m WHERE m.rfq_id = r.id AND m.sent "
                             "AND m.sender_id = %s) AS replied FROM rfq r WHERE r.product_id = %s",
                             (uid, pid), fetch=True) or []
        if rfqs:
            d["cari_pembeli"] = ("selesai", {"rfq_count": len(rfqs)})
            d["negosiasi"] = ("selesai", None) if any(r["replied"] for r in rfqs) else ("berjalan", {"waiting": len(rfqs)})
        elif "cari_pembeli" not in stored or stored["cari_pembeli"]["status"] != "selesai":
            d["cari_pembeli"] = ("berjalan", {"listed": True})
    if execute_query("SELECT 1 FROM export_documents WHERE user_id = %s LIMIT 1", (uid,), fetch=True):
        d.setdefault("dokumen", ("selesai", None))
    return d


# Label tombol "lanjut" per langkah — menjelaskan tujuan klik, bukan sekadar "lanjut".
LINK_LABEL = {
    "profil_produk": "Isi profil produk", "hs_code": "Tentukan HS Code", "kesiapan": "Cek kesiapan dokumen",
    "kemasan_label": "Cek kemasan & label", "dokumen": "Buat dokumen", "badge": "Terbitkan badge",
    "cari_pembeli": "Cari pembeli", "negosiasi": "Balas penawaran", "pengiriman": "Konfirmasi pengiriman",
    "pasca_ekspor": "Selesaikan pasca-ekspor",
}


def _link_for(step_key: str, status: str, result: Optional[dict]) -> tuple:
    """(link, label). Kesiapan yang sudah dijalankan tapi belum lulus → lanjut ke pembuatan dokumen
    (bukan kembali ke agen yang sama, yang membuat pengguna berputar-putar)."""
    link = _BY_KEY[step_key]["link"]
    label = LINK_LABEL.get(step_key, "Lanjut")
    if step_key == "kesiapan" and status == "berjalan":
        missing = (result or {}).get("missing") or []
        return "/demo?tab=docs", ("Buat dokumen yang kurang" if missing else "Lengkapi dokumen")
    return link, label


def compute(journey: dict, stored_rows: list) -> list:
    stored = {r["step_key"]: dict(r) for r in stored_rows}
    derived = _derived(journey, stored)
    status_by_key, out = {}, []
    for s in STEPS:
        row = stored.get(s["key"], {})
        st = row.get("status") or "belum"
        result = row.get("result_json")
        if isinstance(result, str):
            result = json.loads(result)
        if s["key"] in derived and st != "selesai":
            st, extra = derived[s["key"]]
            result = {**(result or {}), **(extra or {})} if extra else result
        blocked_by = [r for r in s["requires"] if status_by_key.get(r) != "selesai"]
        blocked_reason = None
        if st != "selesai" and blocked_by:
            st = "terblokir"
            names = ", ".join(_BY_KEY[b]["title"] for b in blocked_by)
            blocked_reason = f"Selesaikan dulu: {names}. {UNLOCK.get(blocked_by[0], '')}"
        status_by_key[s["key"]] = st
        link, link_label = _link_for(s["key"], st, result)
        out.append({"key": s["key"], "title": s["title"], "status": st, "link": link, "link_label": link_label,
                    "estimated_minutes": s["minutes"], "result": result, "result_ref": row.get("result_ref"),
                    "blocked_reason": blocked_reason, "completed_at": str(row["completed_at"]) if row.get("completed_at") else None})
    return out


def next_best_action(steps: list) -> Optional[dict]:
    """Satu langkah: langkah terawal yang belum selesai & tidak terblokir."""
    for s in steps:
        if s["status"] in ("belum", "berjalan"):
            return {"step_key": s["key"], "title": s["title"], "reason": f"Karena {WHY[s['key']]}.",
                    "how": UNLOCK.get(s["key"]), "estimated_minutes": s["estimated_minutes"], "link": s["link"],
                    "link_label": s.get("link_label"), "in_progress": s["status"] == "berjalan"}
    if all(s["status"] == "selesai" for s in steps):
        return {"step_key": None, "title": "Perjalanan selesai 🎉", "reason": "Semua langkah ekspor sudah selesai.",
                "how": "Mulai perjalanan baru untuk produk atau negara lain.", "estimated_minutes": 0, "link": "/perjalanan"}
    blocked = next(s for s in steps if s["status"] == "terblokir")
    # Arahkan ke langkah penghalang yang BELUM selesai (bukan ke langkah terkunci itu sendiri)
    by_key = {s["key"]: s for s in steps}
    blocker = next((by_key[r] for r in _BY_KEY[blocked["key"]]["requires"]
                    if by_key[r]["status"] != "selesai" and by_key[r]["status"] != "terblokir"), None)
    target = blocker or blocked
    return {"step_key": target["key"], "title": target["title"], "reason": blocked["blocked_reason"],
            "how": blocked["blocked_reason"], "estimated_minutes": target["estimated_minutes"],
            "link": target["link"], "link_label": target.get("link_label"), "blocked": True}


def get_journey(jid: str, user_id: str) -> Optional[dict]:
    j = _journey_row(jid, user_id)
    if not j:
        return None
    rows = execute_query("SELECT * FROM journey_steps WHERE journey_id = %s", (jid,), fetch=True) or []
    steps = compute(j, rows)
    done = sum(1 for s in steps if s["status"] == "selesai")
    return {"id": str(j["id"]), "product_name": j["product_name"], "product_id": str(j["product_id"]) if j["product_id"] else None,
            "destination": j["destination_country"], "destination_name": COUNTRY_NAMES.get(j["destination_country"], j["destination_country"].upper()),
            "status": j["status"], "progress": {"done": done, "total": len(steps), "pct": round(done / len(steps) * 100)},
            "steps": steps, "next_best_action": next_best_action(steps),
            "last_activity_at": str(j["last_activity_at"]), "created_at": str(j["created_at"])}


def list_journeys(user_id: str) -> list:
    rows = execute_query("SELECT id FROM export_journeys WHERE user_id = %s AND status <> 'archived' "
                         "ORDER BY last_activity_at DESC", (user_id,), fetch=True) or []
    return [get_journey(str(r["id"]), user_id) for r in rows]


def next_action_for_user(user_id: Optional[str], product_name: Optional[str] = None) -> Optional[dict]:
    if not user_id:
        return None
    try:
        ids = _active_journey_ids(str(user_id), product_name)
        if not ids:
            return {"step_key": "profil_produk", "title": "Mulai perjalanan ekspor",
                    "reason": "Karena hasil ini bisa disimpan sebagai langkah dalam perjalanan ekspor Anda.",
                    "link": "/perjalanan", "estimated_minutes": 2}
        j = get_journey(ids[0], str(user_id))
        return {**j["next_best_action"], "journey_id": j["id"]} if j else None
    except Exception as e:
        logger.warning(f"next_action_for_user gagal: {e}")
        return None


def idle_journeys(days: int) -> list:
    return execute_query("SELECT id, user_id FROM export_journeys WHERE status = 'active' "
                         "AND last_activity_at < NOW() - make_interval(days => %s)", (days,), fetch=True) or []


def send_reminders() -> dict:
    """Pengingat WhatsApp (opt-in) untuk journey diam > JOURNEY_REMINDER_DAYS hari. Maks 1/journey/hari."""
    from datetime import date
    from app.services.notification_service import notify
    days = int(os.getenv("JOURNEY_REMINDER_DAYS", "3"))
    out = {"checked": 0, "sent": 0, "skipped": 0}
    for r in idle_journeys(days):
        out["checked"] += 1
        j = get_journey(str(r["id"]), str(r["user_id"]))
        nba = (j or {}).get("next_best_action") or {}
        if not nba.get("step_key"):
            continue
        status = notify(str(r["user_id"]), "journey_reminder",
                        f"⏰ Perjalanan ekspor *{j['product_name']}* ke {j['destination_name']} sudah {days} hari diam.\n"
                        f"Langkah berikutnya: *{nba['title']}* (±{nba['estimated_minutes']} menit).\n{nba['reason']}\n"
                        f"Lanjutkan: nusantaraexportai.id{nba['link']}", ref_id=f"{j['id']}:{date.today().isoformat()}")
        out["sent" if status == "sent" else "skipped"] += 1
    return out
