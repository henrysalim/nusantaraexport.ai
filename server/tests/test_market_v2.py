"""Market Gap v2: komponen skor deterministik, data kosong, bobot dibagi ulang."""
from app.services import market_v2_service as mv


def test_components_bounds_and_monotonic():
    assert mv.size_component(0) == 0.0
    assert mv.size_component(1e6) == 0.0 and mv.size_component(5e9) == 1.0
    assert mv.size_component(1e8) < mv.size_component(1e9)
    assert mv.trend_component(-0.5) == 0.0 and mv.trend_component(0.5) == 1.0 and mv.trend_component(0.0) == 0.5
    assert mv.trend_component(None) is None
    assert mv.regulatory_component(0) == 1.0 and mv.regulatory_component(30) == 0.0


def test_missing_component_reweights():
    w = mv.DEFAULT_WEIGHTS
    full, wf = mv.weighted_score({"market_size": 1, "trend": 1, "share_gap": 1, "regulatory": 1, "margin": 1}, w)
    part, wp = mv.weighted_score({"market_size": 1, "trend": 1, "share_gap": 1, "regulatory": 1, "margin": None}, w)
    assert full == part == 100.0
    assert "margin" not in wp and abs(sum(wp.values()) - 1) < 0.01


def test_deterministic():
    comps = {"market_size": 0.7, "trend": 0.4, "share_gap": 0.9, "regulatory": 0.3, "margin": None}
    assert mv.weighted_score(comps, mv.DEFAULT_WEIGHTS) == mv.weighted_score(comps, mv.DEFAULT_WEIGHTS)


def test_margin_requires_inputs():
    assert mv.estimate_margin(None, 100000, "Jerman", "kopi") is None
    assert mv.estimate_margin(12.0, None, "Jerman", "kopi") is None
    m = mv.estimate_margin(12.0, 100000, "Jerman", "kopi")
    assert m["revenue_idr_kg"] == 12 * mv._usd_idr() and m["margin"] is not None


def test_no_data_country(monkeypatch):
    monkeypatch.setattr(mv, "fetch_imports", lambda *a: None)
    monkeypatch.setattr(mv, "_fallback_for", lambda *a: None)
    r = mv.analyze_country("de", "999999", "produk aneh")
    assert r["score"] is None and r["notes"]


def test_hs_too_short():
    import pytest
    with pytest.raises(ValueError):
        mv.rank_countries("09", "kopi")
