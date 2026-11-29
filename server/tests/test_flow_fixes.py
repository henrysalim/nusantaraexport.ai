"""Perbaikan alur: link 'lanjut' tidak berputar, produk agen terkunci, mockup gambar memakai GPT lebih dulu."""
from app.services import journey_service as js
from app.services import export_agent


def _steps(overrides):
    base = {s["key"]: "belum" for s in js.STEPS}
    base.update(overrides)
    rows = []
    for k, st in base.items():
        if st != "belum":
            rows.append({"step_key": k, "status": st, "result_json": {"missing": ["Phytosanitary Certificate"]} if k == "kesiapan" else None,
                         "result_ref": None, "completed_at": None})
    journey = {"user_id": "u1", "product_id": None}
    return js.compute(journey, rows)


def test_kesiapan_berjalan_mengarah_ke_dokumen_bukan_tab_agen(monkeypatch):
    monkeypatch.setattr(js, "_derived", lambda j, s: {})
    steps = _steps({"profil_produk": "selesai", "hs_code": "selesai", "kesiapan": "berjalan"})
    nba = js.next_best_action(steps)
    assert nba["step_key"] == "kesiapan"
    assert nba["link"] == "/demo?tab=docs"
    assert "agent" not in nba["link"]
    assert nba["link_label"]


def test_agen_memaksa_produk_terkunci(monkeypatch):
    seen = []

    def fake_run(name, args, task=None):
        seen.append((name, dict(args)))
        return {"ok": True}

    monkeypatch.setattr(export_agent, "_run_tool", fake_run)
    monkeypatch.setattr(export_agent, "_gemini_key", lambda: "")
    monkeypatch.setattr(export_agent, "_update_journey", lambda *a, **k: None)
    list(export_agent.run_agent("kopi arabica 2 ton ke Jepang", product="kerupuk kemplang", destination="de"))
    prods = {a.get("product_name") or a.get("commodity") or a.get("product_type") for n, a in seen
             if n in ("classify_hs_code", "get_trade_data", "score_readiness", "simulate_cost", "check_packaging")}
    assert prods == {"kerupuk kemplang"}
    dests = {a.get("destination") for n, a in seen if n in ("score_readiness", "check_packaging", "simulate_cost")}
    assert dests == {"de"}
