"""Test ambang relevansi retrieval, RAG guard (fallback rule-based), dan format HS."""
from app.services import rag_guard
from app.services.export_agent import _assemble_plan
from app.services.hscode_service import format_hs
from app.services.vector_store import relevance_score

DF = {"kopi": 4, "ekspor": 12, "korea": 1, "syarat": 3}


def test_relevance_rare_unmatched_terms_lower_score():
    doc = {"kopi", "ekspor", "korea", "syarat"}
    assert relevance_score(["kopi", "ekspor"], doc, DF, 15) == 1.0
    trap = relevance_score(["syarat", "ekspor", "uranium", "korea", "utara"], doc, DF, 15)
    assert trap < 0.6
    assert relevance_score([], doc, DF, 15) == 0.0


def test_guard_rule_based_fallback(monkeypatch):
    monkeypatch.setattr(rag_guard, "_judge_llm", lambda prompt: None)
    res = [{"source": "A", "text": "x", "relevance": 0.9}, {"source": "B", "text": "y", "relevance": 0.2}]
    v = rag_guard.judge("syarat ekspor kopi ke Jerman", res)
    assert [r["source"] for r in v["results"]] == ["A"] and v["answerable"] and v["judge"] == "rule_based"
    v = rag_guard.judge("berapa harga kopi besok pagi", res)
    assert v["answerable"] is False
    assert rag_guard.judge("apa saja", [])["answerable"] is False


def test_guard_llm_filters_irrelevant(monkeypatch):
    monkeypatch.setattr(rag_guard, "_judge_llm", lambda prompt: {"relevant": [1, 9], "answerable": False, "reason": "r"})
    res = [{"source": "A", "text": "x"}, {"source": "B", "text": "y"}]
    v = rag_guard.judge("q", res)
    assert [r["source"] for r in v["results"]] == ["B"] and v["answerable"] is False


def test_plan_escalates_when_not_answerable():
    log = [{"name": "search_regulations", "args": {}, "result": {
        "found": True, "answerable": False, "results": [{"source": "MAFF", "text": "fitosanitari", "category": "Region"}]}}]
    plan = _assemble_plan({"summary": "s", "steps": [], "risks": [], "suggested_documents": []}, log, "agent")
    assert plan.regulation_found and plan.escalation


def test_format_hs():
    assert format_hs("460219.10") == "4602.19.10"
    assert format_hs("090121") == "0901.21"
    assert format_hs("abc") == "abc"
