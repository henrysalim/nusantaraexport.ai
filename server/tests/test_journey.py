"""Export Journey: status & next_best_action (DB offline → hanya journey_steps yang dipakai)."""
from app.services import journey_service as js

J = {"id": "j1", "user_id": "u1", "product_id": None, "product_name": "kopi", "destination_country": "de"}


def rows(**status):
    return [{"step_key": k, "status": v} for k, v in status.items()]


def _st(steps):
    return {s["key"]: s["status"] for s in steps}


def test_empty_journey_starts_with_profile():
    steps = js.compute(J, [])
    assert _st(steps)["profil_produk"] == "belum"
    assert all(s["status"] == "terblokir" for s in steps[1:])
    nba = js.next_best_action(steps)
    assert nba["step_key"] == "profil_produk" and nba["reason"].startswith("Karena")


def test_half_way_next_is_first_open_step():
    steps = js.compute(J, rows(profil_produk="selesai", hs_code="selesai", kesiapan="berjalan"))
    st = _st(steps)
    assert st["kesiapan"] == "berjalan" and st["kemasan_label"] == "belum" and st["dokumen"] == "belum"
    assert st["badge"] == "terblokir"
    nba = js.next_best_action(steps)
    assert nba["step_key"] == "kesiapan" and nba["in_progress"] is True and nba["link"]


def test_blocked_step_explains_unlock():
    steps = js.compute(J, rows(profil_produk="selesai", hs_code="selesai", kemasan_label="selesai"))
    badge = next(s for s in steps if s["key"] == "badge")
    assert badge["status"] == "terblokir"
    assert "Cek kesiapan dokumen" in badge["blocked_reason"]


def test_all_done():
    steps = js.compute(J, rows(**{k: "selesai" for k in js.STEP_KEYS}))
    assert js.next_best_action(steps)["step_key"] is None


def test_exactly_one_next_action():
    steps = js.compute(J, rows(profil_produk="selesai"))
    nba = js.next_best_action(steps)
    assert isinstance(nba, dict) and nba["step_key"] == "hs_code"
