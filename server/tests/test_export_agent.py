"""Test Export Agent: Gemini dan semua tool di-mock (tanpa jaringan/DB)."""
import json

import pytest

from app.services import export_agent as ea

REG = [{"text": "Kopi ke UE wajib sertifikat fitosanitari.", "source": "EU Export Guide", "category": "Region", "rank": 0.5}]


@pytest.fixture
def fake_tools(monkeypatch):
    calls = []

    def mk(name, result):
        def f(**kw):
            calls.append((name, kw))
            return result(kw) if callable(result) else result
        return f

    tools = {
        "classify_hs_code": mk("classify_hs_code", {"hs_code": "0901.21.10", "description": "Kopi sangrai", "confidence": 0.82}),
        "search_regulations": mk("search_regulations", {"found": True, "results": REG}),
        "get_trade_data": mk("get_trade_data", {"live_data": False, "top_destinations": [{"country": "Jerman"}]}),
        "score_readiness": mk("score_readiness", lambda kw: {"document_score": 50, "missing": ["PEB"],
                                                              "required_documents": [{"doc": "NIB", "owned": True}, {"doc": "PEB", "owned": False}],
                                                              "owned_seen": kw.get("owned_documents")}),
        "simulate_cost": mk("simulate_cost", {"total": "Rp 300.000.000", "production_is_estimate": True}),
        "check_packaging": mk("check_packaging", {"required_items": [{"label": "Label Inggris"}]}),
    }
    monkeypatch.setattr(ea, "TOOL_FUNCS", tools)
    monkeypatch.setattr(ea, "log_inference", lambda *a, **k: None)
    return calls


def _fc(*names):
    return {"candidates": [{"content": {"role": "model", "parts": [
        {"functionCall": {"name": n, "args": {"product_name": "kopi", "query": "kopi jerman",
                                              "commodity": "kopi", "destination": "de", "product_type": "kopi"}}}
        for n in names]}}]}


def _text(t):
    return {"candidates": [{"content": {"role": "model", "parts": [{"text": t}]}, "finishReason": "STOP"}]}


FINAL = {"candidates": [{"content": {"parts": [{"text": json.dumps({
    "summary": "Rencana kopi ke Jerman", "steps": [{"order": 1, "title": "Urus PEB", "detail": "via INSW", "feature": "docs"}],
    "risks": [{"level": "high", "desc": "PEB belum ada"}], "suggested_documents": ["PEB"]})}]}}]}


def _scripted(monkeypatch, responses):
    seq = iter(responses)
    sent = []

    def fake(payload, model=None):
        sent.append(payload)
        return next(seq)
    monkeypatch.setattr(ea, "call_gemini", fake)
    monkeypatch.setattr(ea, "_gemini_key", lambda: "test-key")
    return sent


def _final(events):
    assert events[-1]["event"] == "final"
    return events[-1]["data"]["plan"]


def test_loop_runs_tools_then_stops(monkeypatch, fake_tools):
    sent = _scripted(monkeypatch, [
        _fc("classify_hs_code", "search_regulations"),
        _fc("get_trade_data", "score_readiness", "check_packaging"),
        _text("Data cukup."), FINAL,
    ])
    events = list(ea.run_agent("kopi gayo 2 ton ke Jerman", owned_documents=["NIB"]))
    plan = _final(events)
    assert plan["mode"] == "agent"
    assert len(plan["tools_used"]) >= 4
    assert plan["regulation_found"] is True
    assert plan["citations"][0]["source"] == "EU Export Guide"
    assert plan["hs_code"]["code"] == "0901.21.10" and plan["hs_code"]["needs_verification"] is False
    assert [e["event"] for e in events].count("tool_call") == 5
    # functionResponse dikirim balik ke model
    assert any("functionResponse" in p for p in sent[1]["contents"][-1]["parts"])
    # owned_documents diteruskan ke score_readiness walau model tidak mengirimnya
    assert ("score_readiness", {"commodity": "kopi", "destination": "de", "owned_documents": ["NIB"]}) in [
        (n, {k: v for k, v in kw.items() if k in ("commodity", "destination", "owned_documents")}) for n, kw in fake_tools]


def test_step_limit(monkeypatch, fake_tools):
    _scripted(monkeypatch, [_fc("get_trade_data")] * ea.MAX_STEPS + [FINAL])
    events = list(ea.run_agent("loop terus"))
    assert [e["event"] for e in events].count("tool_call") == ea.MAX_STEPS
    assert events[-1]["data"]["ai_metadata"]["finish_reason"] == "MAX_STEPS"


def test_empty_rag_forces_escalation(monkeypatch, fake_tools):
    ea.TOOL_FUNCS["search_regulations"] = lambda **kw: {"found": False, "results": []}
    _scripted(monkeypatch, [_fc("search_regulations"), _text("Tidak ada aturan."), FINAL])
    plan = _final(list(ea.run_agent("ekspor produk langka ke Mars")))
    assert plan["regulation_found"] is False
    assert plan["citations"] == []
    assert "INSW" in plan["escalation"]


def test_model_cannot_inject_citations(monkeypatch, fake_tools):
    bad_final = {"candidates": [{"content": {"parts": [{"text": json.dumps({
        "summary": "x", "steps": [], "risks": [], "suggested_documents": [],
        "citations": [{"source": "Permendag Palsu 99/2099", "excerpt": "karangan"}]})}]}}]}
    _scripted(monkeypatch, [_fc("search_regulations"), _text("ok"), bad_final])
    plan = _final(list(ea.run_agent("kopi ke Jerman")))
    assert [c["source"] for c in plan["citations"]] == ["EU Export Guide"]


def test_rule_based_when_no_key(monkeypatch, fake_tools):
    monkeypatch.setattr(ea, "_gemini_key", lambda: "")
    plan = _final(list(ea.run_agent("kopi 2 ton ke Jerman", quantity_kg=2000)))
    assert plan["mode"] == "rule_based"
    assert set(plan["tools_used"]) >= {"classify_hs_code", "search_regulations", "score_readiness", "simulate_cost"}
    assert plan["steps"], "rencana rule-based harus berisi langkah"


def test_gemini_error_falls_back(monkeypatch, fake_tools):
    def boom(payload, model=None):
        raise RuntimeError("503")
    monkeypatch.setattr(ea, "call_gemini", boom)
    monkeypatch.setattr(ea, "_gemini_key", lambda: "k")
    plan = _final(list(ea.run_agent("kopi ke Jepang")))
    assert plan["mode"] == "rule_based"


def test_unknown_tool_is_reported_not_crash(monkeypatch, fake_tools):
    _scripted(monkeypatch, [{"candidates": [{"content": {"role": "model", "parts": [
        {"functionCall": {"name": "hapus_database", "args": {}}}]}}]}, _text("ok"), FINAL])
    events = list(ea.run_agent("tes"))
    res = [e for e in events if e["event"] == "tool_result"][0]["data"]
    assert res["ok"] is False


def test_dest_code_resolution():
    assert ea._dest_code("Jerman") == "de"
    assert ea._dest_code("germany") == "de"
    assert ea._dest_code("jp") == "jp"
