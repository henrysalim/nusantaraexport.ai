"""
Export Agent — agen ekspor berbasis Gemini function calling.

Berbeda dari chatbot sekali jawab: agen menjalankan loop
  model → panggil tool (layanan nyata) → hasil tool → model → ... → rencana akhir
dengan batas MAX_STEPS langkah.

Tool membungkus layanan yang sudah ada (tidak menduplikasi logika):
  classify_hs_code   → hscode_service.classify_product_hs_code
  search_regulations → vector_store.search_regulations (sumber untuk sitasi)
  get_trade_data     → comtrade_service (live, fallback market_fallback.json)
  score_readiness    → readiness_service.get_required_documents + doc_is_owned
  simulate_cost      → readiness_service.get_cost_breakdown
  check_packaging    → packaging_service.build_checklist

Guardrail anti-halusinasi:
  - Sitasi disusun SERVER dari hasil search_regulations, bukan dari teks model.
  - HS Code + keyakinan diambil dari hasil tool, bukan dari teks model.
  - Bila search_regulations tidak menemukan apa pun → regulation_found=False
    dan rencana wajib menyarankan eskalasi ke instansi resmi.
  - Tanpa GEMINI_API_KEY / Gemini gagal → mode rule-based: tool dijalankan
    berurutan secara deterministik (tetap memberi hasil nyata dari layanan).
"""
import json
import logging
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Dict, Iterator, List, Optional

import requests
from pydantic import BaseModel, Field

from app.services.ai_metadata_service import build_ai_metadata, log_inference
from app.services.mock_data import COUNTRY_NAMES

logger = logging.getLogger(__name__)

MAX_STEPS = 8
GEMINI_TIMEOUT = 45
_TOOL_RESULT_MAX_CHARS = 4000

ESCALATION_CONTACTS = (
    "INSW (insw.go.id), Kemendag (inatrade.kemendag.go.id), Badan Karantina Indonesia "
    "(karantinaindonesia.go.id), atau Klinik Ekspor / Export Center Kemendag terdekat"
)


def _gemini_key() -> str:
    return os.getenv("GEMINI_API_KEY", "").strip().strip('"').strip("'")


def _agent_model() -> str:
    return os.getenv("GEMINI_AGENT_MODEL") or os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"


# ──────────────────────────────────────────────────────────────────────────────
# Output terstruktur
# ──────────────────────────────────────────────────────────────────────────────
class AgentHSCode(BaseModel):
    code: Optional[str] = None
    description: Optional[str] = None
    confidence: Optional[float] = None
    needs_verification: bool = True


class AgentStep(BaseModel):
    order: int
    title: str
    detail: str = ""
    feature: Optional[str] = Field(None, description="Fitur aplikasi terkait, mis. 'docs', 'packaging'")


class AgentRisk(BaseModel):
    level: str = "medium"
    desc: str


class AgentCitation(BaseModel):
    source: str
    excerpt: str
    category: Optional[str] = None
    origin: str = "knowledge_base_internal"
    verified: bool = False


class AgentPlan(BaseModel):
    summary: str
    hs_code: AgentHSCode = AgentHSCode()
    steps: List[AgentStep] = []
    risks: List[AgentRisk] = []
    citations: List[AgentCitation] = []
    suggested_documents: List[str] = []
    regulation_found: bool = False
    escalation: Optional[str] = None
    data_notes: List[str] = []
    tools_used: List[str] = []
    mode: str = "agent"  # "agent" (Gemini) | "openai_fallback" | "rule_based"


# ──────────────────────────────────────────────────────────────────────────────
# Tool implementations (thin wrappers over existing services)
# ──────────────────────────────────────────────────────────────────────────────
def _dest_code(destination: str) -> str:
    """Terima kode ('de') atau nama ('Jerman'/'Germany') → kode 2 huruf (default: apa adanya)."""
    d = (destination or "").strip().lower()
    if d in COUNTRY_NAMES:
        return d
    for code, name in COUNTRY_NAMES.items():
        if d == name.lower():
            return code
    english = {"germany": "de", "japan": "jp", "china": "cn", "usa": "us", "united states": "us",
               "australia": "au", "south korea": "kr", "korea": "kr", "singapore": "sg",
               "netherlands": "nl", "uk": "gb", "united kingdom": "gb"}
    return english.get(d, d[:2] if len(d) == 2 else d)


def tool_classify_hs_code(product_name: str) -> dict:
    from app.services.hscode_service import classify_product_hs_code
    r = classify_product_hs_code(product_name)
    code = r.get("hs_code")
    if not code or code.startswith("0000"):
        return {"hs_code": None, "error": "Klasifikasi HS Code gagal; perlu deskripsi produk yang lebih spesifik."}
    ds = str(r.get("data_source") or "")
    verified = "kurasi internal" in ds  # kode AI independen cocok dengan hs_code_db.json yang dikurasi
    # Heuristik yang sama dengan endpoint /api/compliance/hs-code (estimate_confidence)
    meta = build_ai_metadata(tier="gemini_flash" if "Gemini" in ds or not verified else "rule_based",
                             model="hs-code", finish_reason="STOP", response_time_ms=0,
                             thinking_steps=[], data_sources=[ds or "hs_code_db.json"])
    return {
        "hs_code": code, "description": r.get("description"),
        "mfn_tariff": r.get("mfn_tariff"), "best_fta": r.get("best_fta"),
        "data_source": ds, "verified_in_local_db": verified,
        "confidence": meta.get("confidence"),
    }


def tool_search_regulations(query: str, _task: Optional[str] = None) -> dict:
    """Cari regulasi (ambang relevansi leksikal) lalu saring dengan RAG guard terhadap permintaan asli."""
    from app.services.rag_guard import judge
    from app.services.vector_store import search_regulations
    results = search_regulations(query, n_results=4)
    verdict = judge(_task or query, results)
    return {"found": bool(verdict["results"]), "results": verdict["results"],
            "answerable": verdict["answerable"], "relevance_note": verdict["reason"]}


def tool_get_trade_data(product_name: str, hs_code: str = "") -> dict:
    from app.services import comtrade_service as cs
    prefix = (re.sub(r"\D", "", hs_code or "")[:4]) or cs.resolve_hs_prefix(product_name)
    data, live = None, False
    try:
        if prefix:
            data = cs.fetch_market_analysis(prefix, product_name)
            live = bool(data)
    except Exception as e:
        logger.warning(f"Comtrade live gagal: {e}")
    if not data:
        data = cs.fetch_fallback_analysis(prefix, product_name)
    return {
        "hs_prefix": prefix, "live_data": live, "data_source": data.get("data_source"),
        "top_destinations": (data.get("top_destinations") or [])[:5],
        "gap_score": data.get("gap_score"), "growth": data.get("growth"),
        "global_demand_usd": data.get("global_demand_usd"), "idn_export_usd": data.get("idn_export_usd"),
        "avg_price": data.get("avg_price"),
        "note": None if live else "Data cadangan (market_fallback.json), bukan data live Comtrade.",
    }


def tool_score_readiness(commodity: str, destination: str, owned_documents: Optional[List[str]] = None) -> dict:
    from app.services.readiness_service import doc_is_owned, get_required_documents
    code = _dest_code(destination)
    name = COUNTRY_NAMES.get(code, destination)
    owned = owned_documents or []
    required = get_required_documents(commodity, name, code)
    items = [{"doc": d, "owned": doc_is_owned(d, owned)} for d in required]
    have = sum(1 for i in items if i["owned"])
    return {
        "destination": name, "document_score": int(have / max(len(items), 1) * 100),
        "required_documents": items, "missing": [i["doc"] for i in items if not i["owned"]],
        "note": "Skor hanya dari kelengkapan dokumen; sertifikasi dan kemasan dinilai terpisah.",
    }


def tool_simulate_cost(commodity: str, destination: str, quantity_kg: float = 500,
                       production_price_per_kg: Optional[float] = None) -> dict:
    from app.services.readiness_service import get_cost_breakdown
    code = _dest_code(destination)
    cb = get_cost_breakdown(commodity, COUNTRY_NAMES.get(code, destination),
                            production_price_per_kg=production_price_per_kg, quantity_kg=quantity_kg)
    keep = ("production", "freight", "insurance", "docs", "customs", "total")
    out = {k: (cb.get(k) or {}).get("amount") if isinstance(cb.get(k), dict) else cb.get(k) for k in keep}
    out.update({"quantity_kg": cb.get("quantity_kg"), "source_note": cb.get("source_note"),
                "production_is_estimate": not cb.get("user_provided_price", False)})
    return out


def tool_check_packaging(product_type: str, destination: str) -> dict:
    from app.services.packaging_service import build_checklist
    items = build_checklist(_dest_code(destination), product_type)
    return {
        "required_items": [
            {"label": i.get("label"), "note": i.get("note"), "regulation_ref": i.get("regulation_ref")}
            for i in items if i.get("required")
        ],
        "note": "Checklist aturan kemasan; kemasan nyata belum diaudit (unggah foto untuk audit).",
    }


TOOL_FUNCS: Dict[str, Callable[..., dict]] = {
    "classify_hs_code": tool_classify_hs_code,
    "search_regulations": tool_search_regulations,
    "get_trade_data": tool_get_trade_data,
    "score_readiness": tool_score_readiness,
    "simulate_cost": tool_simulate_cost,
    "check_packaging": tool_check_packaging,
}

TOOL_LABELS = {
    "classify_hs_code": "Klasifikasi HS Code",
    "search_regulations": "Cari regulasi",
    "get_trade_data": "Data perdagangan (UN Comtrade)",
    "score_readiness": "Skor kesiapan dokumen",
    "simulate_cost": "Simulasi biaya",
    "check_packaging": "Aturan kemasan",
}


def _s(desc: str) -> dict:
    return {"type": "STRING", "description": desc}


FUNCTION_DECLARATIONS = [
    {"name": "classify_hs_code", "description": "Klasifikasi produk ke HS Code beserta tarif MFN dan FTA.",
     "parameters": {"type": "OBJECT", "properties": {"product_name": _s("Nama/deskripsi produk")},
                    "required": ["product_name"]}},
    {"name": "search_regulations",
     "description": "Cari regulasi ekspor/impor di knowledge base. WAJIB dipakai sebelum menyebut aturan apa pun.",
     "parameters": {"type": "OBJECT", "properties": {"query": _s("Kata kunci, mis. 'ekspor kopi Uni Eropa'")},
                    "required": ["query"]}},
    {"name": "get_trade_data", "description": "Data pasar UN Comtrade: negara tujuan teratas, celah pasar, pertumbuhan.",
     "parameters": {"type": "OBJECT", "properties": {"product_name": _s("Nama produk"),
                                                     "hs_code": _s("HS Code bila sudah diketahui")},
                    "required": ["product_name"]}},
    {"name": "score_readiness", "description": "Daftar dokumen wajib ke negara tujuan dan mana yang sudah dimiliki.",
     "parameters": {"type": "OBJECT", "properties": {
         "commodity": _s("Komoditas"), "destination": _s("Negara tujuan (kode 2 huruf atau nama)"),
         "owned_documents": {"type": "ARRAY", "items": {"type": "STRING"},
                             "description": "Dokumen yang sudah dimiliki pengguna"}},
         "required": ["commodity", "destination"]}},
    {"name": "simulate_cost", "description": "Estimasi biaya ekspor (produksi, freight, asuransi, dokumen).",
     "parameters": {"type": "OBJECT", "properties": {
         "commodity": _s("Komoditas"), "destination": _s("Negara tujuan"),
         "quantity_kg": {"type": "NUMBER", "description": "Jumlah kg"},
         "production_price_per_kg": {"type": "NUMBER", "description": "HPP per kg (Rp), bila diketahui"}},
         "required": ["commodity", "destination"]}},
    {"name": "check_packaging", "description": "Elemen label/kemasan wajib untuk negara tujuan.",
     "parameters": {"type": "OBJECT", "properties": {"product_type": _s("Jenis produk"),
                                                     "destination": _s("Negara tujuan")},
                    "required": ["product_type", "destination"]}},
]

AGENT_SYSTEM_PROMPT = """Anda adalah Export Agent NusantaraExport.AI untuk UMKM Indonesia.
Tugas: susun rencana ekspor yang bisa dijalankan dengan MEMANGGIL TOOL untuk data nyata.

Aturan:
1. Panggil tool yang relevan. Untuk rencana ekspor lengkap biasanya: classify_hs_code, search_regulations,
   get_trade_data, score_readiness, check_packaging, dan simulate_cost bila jumlah diketahui.
2. JANGAN menyebut nomor regulasi, tarif, atau syarat yang tidak muncul di hasil tool.
   Bila search_regulations tidak menemukan hasil atau answerable=false, katakan dasar regulasinya tidak
   ditemukan dan sarankan menghubungi instansi resmi. Jangan memakai potongan yang tidak relevan.
6. Bila permintaan menanyakan hal yang tidak bisa dipastikan (harga/kejadian masa depan, kuota tahun mendatang,
   data izin milik pengguna, nama petugas, jaminan lolos pemeriksaan, hal fiktif), katakan dengan jelas bahwa
   hal itu tidak bisa dipastikan oleh sistem, lalu arahkan ke instansi resmi. Jangan menebak.
3. Jangan mengarang angka. Semua angka harus berasal dari hasil tool.
4. Bahasa Indonesia yang sederhana dan ramah untuk pelaku UMKM.
5. Setelah data cukup, berhenti memanggil tool dan tulis ringkasan rencana singkat.
7. Bila pesan pengguna memuat "Produk (terkunci)" dan/atau "Negara tujuan (terkunci)", HANYA bahas produk dan
   negara itu pada semua tool dan rencana. Bila permintaan menyebut produk/negara lain, abaikan dan beri tahu
   bahwa produk lain perlu perjalanan ekspor baru."""

FINAL_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "STRING"},
        "steps": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "order": {"type": "INTEGER"}, "title": {"type": "STRING"}, "detail": {"type": "STRING"},
            "feature": {"type": "STRING", "enum": ["hs_code", "readiness", "packaging", "docs", "market",
                                                  "nego", "calendar", "marketplace", "none"]}},
            "required": ["order", "title", "detail"]}},
        "risks": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "level": {"type": "STRING", "enum": ["low", "medium", "high"]}, "desc": {"type": "STRING"}},
            "required": ["level", "desc"]}},
        "suggested_documents": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["summary", "steps", "risks", "suggested_documents"],
}


# ──────────────────────────────────────────────────────────────────────────────
# Gemini REST helper (mockable di test)
# ──────────────────────────────────────────────────────────────────────────────
def call_gemini(payload: dict, model: Optional[str] = None) -> dict:
    """POST generateContent; raise bila gagal. Dipisah agar mudah di-mock."""
    model = model or _agent_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    resp = requests.post(url, headers={"x-goog-api-key": _gemini_key()}, json=payload, timeout=GEMINI_TIMEOUT)
    resp.raise_for_status()
    return resp.json()


_PRODUCT_ARGS = {"classify_hs_code": ("product_name",), "get_trade_data": ("product_name",),
                 "score_readiness": ("commodity",), "simulate_cost": ("commodity",),
                 "check_packaging": ("product_type",)}
_DEST_ARGS = {"score_readiness": ("destination",), "simulate_cost": ("destination",),
              "check_packaging": ("destination",)}


def _run_tool(name: str, args: dict, task: Optional[str] = None) -> dict:
    fn = TOOL_FUNCS.get(name)
    if not fn:
        return {"error": f"Tool tidak dikenal: {name}"}
    try:
        if name == "search_regulations":
            return fn(**{k: v for k, v in (args or {}).items() if k != "_task"}, _task=task)
        return fn(**(args or {}))
    except TypeError as e:
        return {"error": f"Argumen tool tidak valid: {e}"}
    except Exception as e:
        logger.warning(f"Tool {name} gagal: {e}")
        return {"error": f"Tool {name} gagal dijalankan."}


def _truncate(obj: Any) -> Any:
    s = json.dumps(obj, ensure_ascii=False, default=str)
    if len(s) <= _TOOL_RESULT_MAX_CHARS:
        return obj
    return {"truncated": True, "preview": s[:_TOOL_RESULT_MAX_CHARS]}


def _brief(name: str, result: dict) -> str:
    """Ringkasan satu baris untuk ditampilkan di UI."""
    if result.get("error"):
        return result["error"]
    if name == "classify_hs_code":
        return f"HS {result.get('hs_code')} — {str(result.get('description') or '')[:80]}"
    if name == "search_regulations":
        n = len(result.get("results") or [])
        return f"{n} regulasi ditemukan" if n else "Tidak ada regulasi yang cocok di knowledge base"
    if name == "get_trade_data":
        tops = ", ".join(d.get("country", "") for d in (result.get("top_destinations") or [])[:3])
        return f"Pasar teratas: {tops} ({'live' if result.get('live_data') else 'data cadangan'})"
    if name == "score_readiness":
        return f"Skor dokumen {result.get('document_score')}/100, kurang {len(result.get('missing') or [])} dokumen"
    if name == "simulate_cost":
        return f"Total estimasi {result.get('total')}"
    if name == "check_packaging":
        return f"{len(result.get('required_items') or [])} elemen kemasan wajib"
    return "selesai"


def _event(kind: str, **data) -> dict:
    return {"event": kind, "data": data}


# ──────────────────────────────────────────────────────────────────────────────
# Plan assembly (server-side guardrails)
# ──────────────────────────────────────────────────────────────────────────────
def _assemble_plan(draft: dict, tool_log: List[dict], mode: str) -> AgentPlan:
    citations: List[AgentCitation] = []
    seen = set()
    hs = AgentHSCode()
    notes: List[str] = []
    for t in tool_log:
        r = t["result"]
        if t["name"] == "search_regulations":
            for reg in r.get("results") or []:
                key = (reg.get("source"), reg.get("text", "")[:60])
                if key in seen:
                    continue
                seen.add(key)
                citations.append(AgentCitation(source=reg.get("source") or "Knowledge base",
                                               excerpt=(reg.get("text") or "")[:300],
                                               category=reg.get("category")))
        elif t["name"] == "classify_hs_code" and r.get("hs_code"):
            conf = r.get("confidence")
            hs = AgentHSCode(code=r.get("hs_code"), description=r.get("description"), confidence=conf,
                             needs_verification=(not r.get("verified_in_local_db", True))
                             or conf is None or conf < 0.6)
        elif t["name"] == "get_trade_data" and not r.get("live_data"):
            notes.append("Data pasar berasal dari data cadangan, bukan Comtrade live.")
        elif t["name"] == "simulate_cost" and r.get("production_is_estimate"):
            notes.append("Biaya produksi adalah estimasi; isi HPP Anda untuk hasil akurat.")

    regulation_found = bool(citations)
    searches = [t["result"] for t in tool_log if t["name"] == "search_regulations"]
    answerable = any(r.get("answerable", True) for r in searches)
    escalation = None
    if searches and regulation_found and not answerable:
        escalation = ("Sebagian permintaan ini tidak bisa dipastikan dari knowledge base kami. "
                      f"Jangan mengandalkan perkiraan; konfirmasi ke {ESCALATION_CONTACTS}.")
    if not regulation_found:
        escalation = ("Dasar regulasi untuk permintaan ini tidak ditemukan di knowledge base kami. "
                      f"Jangan mengandalkan perkiraan; konfirmasi ke {ESCALATION_CONTACTS}.")
    if citations:
        notes.append("Sitasi berasal dari knowledge base internal dan belum diverifikasi ulang ke dokumen resmi.")

    steps = []
    for i, s in enumerate(draft.get("steps") or [], start=1):
        try:
            feat = s.get("feature")
            steps.append(AgentStep(order=int(s.get("order") or i), title=str(s.get("title") or "")[:160],
                                   detail=str(s.get("detail") or "")[:600],
                                   feature=None if feat in (None, "none") else feat))
        except Exception:
            continue
    risks = []
    for r in draft.get("risks") or []:
        try:
            lvl = r.get("level") if r.get("level") in ("low", "medium", "high") else "medium"
            risks.append(AgentRisk(level=lvl, desc=str(r.get("desc") or "")[:400]))
        except Exception:
            continue

    return AgentPlan(
        summary=str(draft.get("summary") or "")[:1500],
        hs_code=hs, steps=steps, risks=risks, citations=citations,
        suggested_documents=[str(d)[:120] for d in (draft.get("suggested_documents") or [])][:12],
        regulation_found=regulation_found, escalation=escalation, data_notes=notes,
        tools_used=[t["name"] for t in tool_log], mode=mode,
    )


def _rule_based_draft(task: str, tool_log: List[dict]) -> dict:
    """Rencana deterministik dari hasil tool (dipakai bila Gemini tidak tersedia)."""
    by = {t["name"]: t["result"] for t in tool_log}
    steps, order = [], 1

    def add(title, detail, feature):
        nonlocal order
        steps.append({"order": order, "title": title, "detail": detail, "feature": feature})
        order += 1

    hs = by.get("classify_hs_code") or {}
    if hs.get("hs_code"):
        add("Pastikan HS Code", f"Perkiraan HS {hs['hs_code']}. Verifikasi di INSW sebelum mengisi PEB.", "hs_code")
    rd = by.get("score_readiness") or {}
    if rd.get("missing"):
        add("Lengkapi dokumen wajib", "Belum ada: " + ", ".join(rd["missing"][:6]), "readiness")
    pk = by.get("check_packaging") or {}
    if pk.get("required_items"):
        add("Sesuaikan kemasan & label", "Wajib: " + ", ".join(i["label"] for i in pk["required_items"][:5]),
            "packaging")
    add("Buat dokumen ekspor", "Invoice, packing list, dan perhitungan biaya dari fitur Dokumen.", "docs")
    add("Cari pembeli", "Tampilkan produk di marketplace dan siapkan penawaran.", "marketplace")
    risks = []
    if rd.get("missing"):
        risks.append({"level": "high", "desc": f"{rd['missing'][0]} belum ada — pengiriman bisa ditolak."})
    return {
        "summary": f"Rencana awal untuk: {task}. Disusun otomatis dari data layanan (mode tanpa AI generatif).",
        "steps": steps, "risks": risks,
        "suggested_documents": [d["doc"] for d in (rd.get("required_documents") or [])][:10],
    }


# ──────────────────────────────────────────────────────────────────────────────
# Main loop
# ──────────────────────────────────────────────────────────────────────────────
def _guess_destination(task: str) -> Optional[str]:
    t = task.lower()
    names = {**{v.lower(): k for k, v in COUNTRY_NAMES.items()},
             "germany": "de", "japan": "jp", "china": "cn", "amerika": "us", "korea": "kr", "eropa": "de"}
    for name, code in names.items():
        if name in t:
            return code
    return None


def _rule_based_tools(task: str, product: Optional[str], destination: Optional[str],
                      quantity_kg: Optional[float]) -> List[tuple]:
    product = product or task
    dest = destination or _guess_destination(task) or "sg"
    calls = [
        ("classify_hs_code", {"product_name": product}),
        ("search_regulations", {"query": f"{product} {COUNTRY_NAMES.get(dest, dest)}"}),
        ("get_trade_data", {"product_name": product}),
        ("score_readiness", {"commodity": product, "destination": dest}),
        ("check_packaging", {"product_type": product, "destination": dest}),
    ]
    if quantity_kg:
        calls.append(("simulate_cost", {"commodity": product, "destination": dest, "quantity_kg": quantity_kg}))
    return calls


def _update_journey(user_id: Optional[str], tool_log: List[dict], product: Optional[str],
                    destination: Optional[str]) -> Optional[dict]:
    """Buat/perbarui Export Journey dari hasil tool, lalu kembalikan langkah berikutnya."""
    if not user_id:
        return None
    try:
        from app.services import journey_service as js
        by = {t["name"]: t for t in tool_log}
        prod = product or (by.get("classify_hs_code") or {}).get("args", {}).get("product_name") \
            or (by.get("score_readiness") or {}).get("args", {}).get("commodity")
        dest = destination or (by.get("score_readiness") or {}).get("args", {}).get("destination")
        if prod and dest and not js._active_journey_ids(user_id, prod):
            js.create_journey(user_id, prod, _dest_code(dest))
        hs = (by.get("classify_hs_code") or {}).get("result") or {}
        if hs.get("hs_code"):
            js.record_step(user_id, "hs_code", "selesai", result_ref=hs["hs_code"],
                           result={"hs_code": hs["hs_code"], "confidence": hs.get("confidence")}, product_name=prod)
        rd = (by.get("score_readiness") or {}).get("result") or {}
        if "document_score" in rd:
            js.record_step(user_id, "kesiapan", "selesai" if rd["document_score"] >= js.READINESS_PASS else "berjalan",
                           result={"score": rd["document_score"], "missing": (rd.get("missing") or [])[:8]},
                           product_name=prod)
        return js.next_action_for_user(user_id, prod)
    except Exception as e:
        logger.warning(f"Journey update dari agent gagal (non-kritis): {e}")
        return None


def run_agent(task: str, product: Optional[str] = None, destination: Optional[str] = None,
              quantity_kg: Optional[float] = None, owned_documents: Optional[List[str]] = None,
              user_id: Optional[str] = None) -> Iterator[dict]:
    """
    Generator event: {"event": "status"|"tool_call"|"tool_result"|"final"|"error", "data": {...}}.
    Event terakhir selalu "final" berisi AgentPlan + ai_metadata.
    """
    t0 = time.monotonic()
    tool_log: List[dict] = []
    mode, model_used, finish = "agent", _agent_model(), "STOP"
    draft_text = ""

    context_bits = [task]
    if product:
        context_bits.append(f"Produk (terkunci): {product}")
    if destination:
        context_bits.append(f"Negara tujuan (terkunci): {destination}")
    if quantity_kg:
        context_bits.append(f"Jumlah: {quantity_kg} kg")
    if owned_documents:
        context_bits.append("Dokumen yang sudah dimiliki: " + ", ".join(owned_documents))
    user_text = "\n".join(context_bits)

    def execute_batch(calls: List[tuple], step: int):
        """Jalankan semua tool dari satu giliran model secara paralel; urutan log tetap."""
        prepared = []
        for name, args in calls:
            args = dict(args or {})
            # Guardrail: bila produk/negara dikunci dari perjalanan aktif, argumen tool dipaksa sama
            # sehingga model tidak bisa berpindah ke produk lain di tengah jalan.
            if product:
                for k in _PRODUCT_ARGS.get(name, ()):
                    args[k] = product
            if destination:
                for k in _DEST_ARGS.get(name, ()):
                    args[k] = destination
            if name == "score_readiness" and owned_documents and not args.get("owned_documents"):
                args["owned_documents"] = owned_documents
            prepared.append((name, args))
            yield _event("tool_call", step=step, name=name, label=TOOL_LABELS.get(name, name), args=args)
        results: List[Optional[dict]] = [None] * len(prepared)
        with ThreadPoolExecutor(max_workers=min(6, len(prepared)) or 1) as pool:
            futures = {pool.submit(_run_tool, n, a, task): i for i, (n, a) in enumerate(prepared)}
            for fut in as_completed(futures):
                i = futures[fut]
                name = prepared[i][0]
                results[i] = fut.result()
                yield _event("tool_result", step=step, name=name, label=TOOL_LABELS.get(name, name),
                             brief=_brief(name, results[i]), ok=not results[i].get("error"))
        for (name, args), result in zip(prepared, results):
            tool_log.append({"name": name, "args": args, "result": result})
        return results

    gemini_ok = bool(_gemini_key())
    if gemini_ok:
        contents = [{"role": "user", "parts": [{"text": user_text}]}]
        base = {
            "system_instruction": {"parts": [{"text": AGENT_SYSTEM_PROMPT}]},
            "tools": [{"functionDeclarations": FUNCTION_DECLARATIONS}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048},
        }
        try:
            for step in range(1, MAX_STEPS + 1):
                yield _event("status", step=step, message="AI sedang merencanakan langkah...")
                data = call_gemini({**base, "contents": list(contents)})
                cand = (data.get("candidates") or [{}])[0]
                content = cand.get("content") or {"role": "model", "parts": []}
                content.setdefault("role", "model")
                parts = content.get("parts") or []
                calls = [p["functionCall"] for p in parts if "functionCall" in p]
                contents.append(content)
                if not calls:
                    draft_text = "".join(p.get("text", "") for p in parts if "text" in p).strip()
                    finish = cand.get("finishReason", "STOP")
                    break
                batch = [(fc.get("name"), fc.get("args") or {}) for fc in calls]
                results = yield from execute_batch(batch, step)
                contents.append({"role": "user", "parts": [
                    {"functionResponse": {"name": name, "response": {"result": _truncate(res)}}}
                    for (name, _), res in zip(batch, results)]})
            else:
                finish = "MAX_STEPS"
                yield _event("status", step=MAX_STEPS, message="Batas langkah tercapai, menyusun rencana.")
        except Exception as e:
            logger.warning(f"Export Agent Gemini loop gagal, beralih ke rule-based: {e}")
            gemini_ok = False

    if not gemini_ok:
        mode, model_used, finish = "rule_based", "rule-based-agent", "STOP"
        done = {t["name"] for t in tool_log}
        pending = [c for c in _rule_based_tools(task, product, destination, quantity_kg) if c[0] not in done]
        if pending:
            yield from execute_batch(pending, 1)

    # ── Rencana akhir terstruktur ──
    draft: dict = {}
    if mode == "agent":
        try:
            transcript = json.dumps([{"tool": t["name"], "result": _truncate(t["result"])} for t in tool_log],
                                    ensure_ascii=False, default=str)
            prompt = (
                f"Permintaan pengguna:\n{user_text}\n\nHasil tool (satu-satunya sumber fakta):\n{transcript}\n\n"
                f"Catatan agen:\n{draft_text}\n\n"
                "Susun rencana ekspor final dalam JSON sesuai skema. Langkah berurutan dan bisa dikerjakan UMKM. "
                "Jangan menambah angka, nomor regulasi, atau syarat yang tidak ada di hasil tool."
            )
            data = call_gemini({
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048,
                                     "responseMimeType": "application/json", "responseSchema": FINAL_SCHEMA},
            })
            parts = ((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
            raw = "".join(p.get("text", "") for p in parts)
            draft = json.loads(raw)
        except Exception as e:
            logger.warning(f"Export Agent final JSON gagal, memakai rencana rule-based: {e}")
            draft = {}
    if not draft and mode == "rule_based":
        # Gemini gagal (mis. 429): tool tetap dijalankan deterministik, rencana ditulis OpenAI
        from app.services import openai_fallback
        if openai_fallback.available():
            transcript = json.dumps([{"tool": t["name"], "result": _truncate(t["result"])} for t in tool_log],
                                    ensure_ascii=False, default=str)
            raw = openai_fallback.complete(
                f"Permintaan pengguna:\n{user_text}\n\nHasil tool (satu-satunya sumber fakta):\n{transcript}\n\n"
                "Susun rencana ekspor JSON dengan kunci: summary (string), steps (array of {order, title, detail, "
                "feature: hs_code|readiness|packaging|docs|market|nego|calendar|marketplace|none}), "
                "risks (array of {level: low|medium|high, desc}), suggested_documents (array of string). "
                "Jangan menambah angka, nomor regulasi, atau syarat yang tidak ada di hasil tool.",
                system=AGENT_SYSTEM_PROMPT, json_mode=True, max_tokens=2500)
            try:
                draft = json.loads(raw) if raw else {}
            except Exception:
                draft = {}
            if draft:
                mode, model_used = "openai_fallback", openai_fallback.model_name()
    if not draft:
        draft = _rule_based_draft(task, tool_log)
        if mode == "agent" and draft_text:
            draft["summary"] = draft_text[:1500]

    plan = _assemble_plan(draft, tool_log, mode)
    next_action = _update_journey(user_id, tool_log, product, destination)
    elapsed = int((time.monotonic() - t0) * 1000)
    meta = build_ai_metadata(
        tier={"agent": "gemini_flash", "openai_fallback": "backup_llm"}.get(mode, "rule_based"),
        model=model_used, finish_reason=finish,
        response_time_ms=elapsed, thinking_steps=[f"{TOOL_LABELS.get(t['name'], t['name'])}" for t in tool_log],
        data_sources=sorted({TOOL_LABELS.get(t["name"], t["name"]) for t in tool_log}) or ["Rule-based"],
        temperature=0.2,
    )
    log_inference("export_agent", meta)
    yield _event("final", plan=plan.model_dump(), ai_metadata=meta, next_best_action=next_action)
