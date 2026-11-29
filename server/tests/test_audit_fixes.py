"""Regresi untuk bug yang ditemukan saat audit (docs/lomba/AUDIT.md)."""
import os

import pytest

from app.services.llm_service import LLMService
from app.services.pdf_service import generate_doc
from app.services.readiness_service import doc_is_owned


# ── PDF: kolom NULL dari DB tidak boleh membuat generator crash ──────────────
@pytest.mark.parametrize("doc_type", ["invoice", "packing-list", "perhitungan-biaya", "surat-penawaran"])
def test_generate_doc_tolerates_none_fields(doc_type):
    draft = {
        "company_name": "Kopi Uji", "owner_name": None, "buyer_name": None,
        "product_name": "Kopi Gayo", "hs_code": "090121", "qty_kg": None,
        "items": [{"description": "Kopi", "quantity": 10, "unit_price": 8.5}],
    }
    path = generate_doc(doc_type, draft)
    try:
        with open(path, "rb") as f:
            assert f.read(5) == b"%PDF-"
    finally:
        os.remove(path)


# ── Readiness: nama dokumen dari Gemini vs nama dari frontend ────────────────
@pytest.mark.parametrize("required,owned", [
    ("NIB (Nomor Induk Berusaha)", True),
    ("Commercial Invoice", True),
    ("Packing List", True),
    ("Phytosanitary Certificate", False),
    ("PEB (Pemberitahuan Ekspor Barang)", False),
    ("Bill of Lading", False),
])
def test_doc_is_owned(required, owned):
    assert doc_is_owned(required, ["NIB", "Commercial Invoice", "Packing List"]) is owned


def test_doc_alias_coo_matches_ska():
    assert doc_is_owned("Surat Keterangan Asal (SKA)", ["COO"])


# ── LLM: tier rule-based selalu mengembalikan dict berisi "answer" ───────────
@pytest.mark.parametrize("prompt", [
    "simulasi rute dry run kopi", "bantu nego tawaran buyer",
    "apa syarat dokumen ekspor", "halo",
])
def test_rule_based_fallback_returns_dict(prompt):
    res = LLMService.generate_response(prompt, context="konteks uji")
    assert isinstance(res, dict)
    assert res["ai_tier"] == "rule_based"
    assert isinstance(res["answer"], str) and len(res["answer"]) > 20


# ── HS Code: tanpa Gemini tetap memberi kode dari DB lokal (kata kunci) ─────
@pytest.mark.parametrize("name,expected", [
    ("kopi gayo", "0901.21.10"),
    ("biji kopi hijau", "0901.11.10"),
    ("keripik singkong pedas", "2005.99.90"),
    ("jahe bubuk", "0910.12.00"),
])
def test_hs_keyword_fallback_without_gemini(name, expected):
    from app.services.hscode_service import classify_product_hs_code
    r = classify_product_hs_code(name)
    assert r["hs_code"] == expected
    assert "perlu verifikasi" in r["data_source"]


def test_hs_unknown_product_without_gemini_is_marked_failed():
    from app.services.hscode_service import classify_product_hs_code
    r = classify_product_hs_code("pesawat luar angkasa")
    assert r["hs_code"] == "0000.00.00"
