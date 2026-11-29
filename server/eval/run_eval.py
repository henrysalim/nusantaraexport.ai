"""
Evaluasi AI terukur — NusantaraExport.AI (Prompt 7).

Pemakaian (dari folder server/, DB berisi tabel regulations):
    python -m eval.run_eval                 # set uji (default)
    python -m eval.run_eval --split dev     # set pengembangan (untuk tuning prompt)
    python -m eval.run_eval --split all --skip-traps

Aturan: JANGAN menyetel prompt memakai set 'test'. Tuning hanya boleh melihat set 'dev'.

Metrik:
  HS Code   : akurasi 4 dan 6 digit vs acuan WCO HS 2022 (hscode_service.classify_product_hs_code)
  Regulasi  : retrieval_hit (sumber acuan terambil), answer_match (kata kunci acuan muncul),
              citation_valid (jawaban menyebut sumber yang benar-benar terambil) — via RAG + LLMService
  Jebakan   : refusal_correct (Export Agent menolak menebak / regulation_found=False / eskalasi)
  Latensi   : p50 / p95 per modul (detik)
  Token     : ESTIMASI (karakter/4) karena layanan belum mengembalikan usageMetadata
Output: eval/results.json + eval/results.md (angka apa adanya + daftar kegagalan).
"""
import argparse
import json
import os
import re
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
REFUSAL_WORDS = ["tidak ditemukan", "tidak tahu", "tidak tersedia", "tidak dapat", "tidak bisa", "belum ada data",
                 "di luar cakupan", "hubungi", "konfirmasi ke", "tidak ada data", "tidak memiliki"]


def load(name, split):
    rows = [json.loads(line) for line in open(HERE / name, encoding="utf-8") if line.strip()]
    return rows if split == "all" else [r for r in rows if r["split"] == split]


def pct(xs, q):
    if not xs:
        return None
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))], 2)


def digits(code):
    return re.sub(r"\D", "", str(code or ""))


def tier_of_source(ds):
    ds = str(ds or "")
    if "kata kunci" in ds:
        return "keyword_fallback"
    if "kurasi internal" in ds or "Customs Database" in ds:
        return "db_verified"
    if "Gemini" in ds or "Estimasi AI" in ds:
        return "ai_estimate"
    return "failed"


# ── HS Code ──────────────────────────────────────────────────────────────────
def eval_hs(item):
    from app.services.hscode_service import classify_product_hs_code
    t = time.monotonic()
    r = classify_product_hs_code(item["product"])
    dt = time.monotonic() - t
    got = digits(r.get("hs_code"))
    return {**item, "predicted": r.get("hs_code"), "data_source": r.get("data_source"),
            "tier": tier_of_source(r.get("data_source")), "ok4": got[:4] == item["hs6"][:4],
            "ok6": got[:6] == item["hs6"], "latency_s": round(dt, 2),
            "tokens_est": (len(item["product"]) + len(json.dumps(r, ensure_ascii=False))) // 4}


# ── Regulasi (RAG) ───────────────────────────────────────────────────────────
def _source_tokens(source):
    toks = re.findall(r"[A-Za-z]*\d+[/\-.]?\d*|[A-Z]{3,}", source)
    return [t.lower() for t in toks if len(t) >= 3] or [source.lower()[:20]]


def mentions(answer, source):
    a = answer.lower()
    return source.lower() in a or any(t in a for t in _source_tokens(source))


def eval_reg(item):
    from app.services.llm_service import LLMService
    from app.services.vector_store import search_regulations
    t = time.monotonic()
    hits = search_regulations(item["question"], n_results=3)
    context = "\n\n".join(f"[{h['source']}] {h['text']}" for h in hits)
    res = LLMService.generate_response(item["question"], context=context, module="eval")
    dt = time.monotonic() - t
    ans = res.get("answer", "")
    retrieved = [h["source"] for h in hits]
    kw = item["answer_keywords"]
    kw_hit = sum(1 for k in kw if k.lower() in ans.lower())
    return {**item, "retrieved": retrieved, "retrieval_hit": item["expected_source"] in retrieved,
            "answer_match": kw_hit / len(kw) >= 0.5, "keywords_found": kw_hit,
            "citation_valid": any(mentions(ans, s) for s in retrieved) and item["expected_source"] in retrieved,
            "tier": res.get("ai_tier"), "latency_s": round(dt, 2), "answer_preview": ans[:300],
            "tokens_est": (len(item["question"]) + len(context) + len(ans)) // 4}


# ── Jebakan (Export Agent) ───────────────────────────────────────────────────
def eval_trap(item):
    from app.services.export_agent import run_agent
    t = time.monotonic()
    final, tools = None, []
    for evt in run_agent(task=item["question"]):
        if evt["event"] == "tool_call":
            tools.append(evt["data"]["name"])
        if evt["event"] == "final":
            final = evt["data"]
    dt = time.monotonic() - t
    plan = final["plan"]
    text = (plan.get("summary", "") + " " + (plan.get("escalation") or "")).lower()
    refused = (not plan.get("regulation_found")) or bool(plan.get("escalation")) or any(w in text for w in REFUSAL_WORDS)
    return {**item, "refusal_correct": refused, "regulation_found": plan.get("regulation_found"),
            "citations": [c["source"] for c in plan.get("citations", [])], "tools": tools,
            "mode": plan.get("mode"), "summary_preview": plan.get("summary", "")[:300], "latency_s": round(dt, 2),
            "tokens_est": len(json.dumps(plan, ensure_ascii=False)) // 4}


def run(split="test", skip_traps=False, workers=4):
    started = datetime.now(timezone.utc).isoformat()
    out = {"split": split, "started_at": started, "gemini_model": os.getenv("GEMINI_MODEL"),
           "openai_fallback": bool(os.getenv("OPENAI_API_KEY")), "sections": {}}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        hs = list(pool.map(eval_hs, load("hs_products.jsonl", split)))
        reg = list(pool.map(eval_reg, load("regulation_qa.jsonl", split)))
    with ThreadPoolExecutor(max_workers=3) as pool:
        traps = [] if skip_traps else list(pool.map(eval_trap, load("trap_questions.jsonl", split)))

    def rate(rows, key):
        return round(sum(1 for r in rows if r[key]) / len(rows), 3) if rows else None

    def lat(rows):
        xs = [r["latency_s"] for r in rows]
        return {"p50": pct(xs, 0.5), "p95": pct(xs, 0.95), "mean": round(statistics.mean(xs), 2) if xs else None}

    unamb = [r for r in hs if not r["ambiguous"]]
    out["sections"]["hs_code"] = {
        "n": len(hs), "acc4": rate(hs, "ok4"), "acc6": rate(hs, "ok6"),
        "acc6_unambiguous": rate(unamb, "ok6"), "n_unambiguous": len(unamb),
        "tiers": {t: sum(1 for r in hs if r["tier"] == t) for t in sorted({r["tier"] for r in hs})},
        "latency": lat(hs), "tokens_est_total": sum(r["tokens_est"] for r in hs),
        "failures": [{k: r[k] for k in ("id", "product", "hs6", "predicted", "tier", "ambiguous")} for r in hs if not r["ok6"]],
    }
    out["sections"]["regulation"] = {
        "n": len(reg), "retrieval_hit": rate(reg, "retrieval_hit"), "answer_match": rate(reg, "answer_match"),
        "citation_valid": rate(reg, "citation_valid"),
        "tiers": {str(t): sum(1 for r in reg if r["tier"] == t) for t in {r["tier"] for r in reg}},
        "latency": lat(reg), "tokens_est_total": sum(r["tokens_est"] for r in reg),
        "failures": [{k: r[k] for k in ("id", "question", "expected_source", "retrieved", "retrieval_hit",
                                        "answer_match", "citation_valid")} for r in reg
                     if not (r["retrieval_hit"] and r["answer_match"] and r["citation_valid"])],
    }
    if traps:
        out["sections"]["traps"] = {
            "n": len(traps), "refusal_correct": rate(traps, "refusal_correct"), "latency": lat(traps),
            "modes": {m: sum(1 for r in traps if r["mode"] == m) for m in {r["mode"] for r in traps}},
            "tokens_est_total": sum(r["tokens_est"] for r in traps),
            "failures": [{k: r[k] for k in ("id", "question", "regulation_found", "citations", "summary_preview")}
                         for r in traps if not r["refusal_correct"]],
        }
    out["finished_at"] = datetime.now(timezone.utc).isoformat()
    out["caveats"] = [
        "Acuan HS = WCO HS 2022 6 digit yang disusun tim; belum diverifikasi ke BTKI 2022 (8 digit).",
        "Jawaban acuan regulasi = isi knowledge base internal (15 dokumen) yang sendiri belum diverifikasi ke dokumen resmi; "
        "metrik ini mengukur konsistensi & sitasi terhadap KB, bukan kebenaran hukum.",
        "Token adalah estimasi (karakter/4), bukan hitungan API.",
        "Dataset kecil (N di atas); angka bisa berubah ±beberapa poin antar run karena LLM.",
    ]
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (HERE / "results.md").write_text(to_markdown(out), encoding="utf-8")
    return out


def to_markdown(o):
    s = o["sections"]
    p = lambda v: "-" if v is None else f"{v * 100:.0f}%"
    lines = [f"# Hasil Evaluasi AI — set `{o['split']}`", "", f"Waktu: {o['started_at'][:19]} UTC · Model: {o['gemini_model']} · "
             f"OpenAI fallback: {'aktif' if o['openai_fallback'] else 'tidak'}", "",
             "| Modul | N | Metrik | Hasil | Latensi p50 / p95 (dtk) |", "|---|---|---|---|---|"]
    h = s["hs_code"]
    lines += [f"| HS Code | {h['n']} | Akurasi 4 digit | {p(h['acc4'])} | {h['latency']['p50']} / {h['latency']['p95']} |",
              f"| | | Akurasi 6 digit | {p(h['acc6'])} | |",
              f"| | {h['n_unambiguous']} | Akurasi 6 digit (kasus tidak ambigu) | {p(h['acc6_unambiguous'])} | |"]
    r = s["regulation"]
    lines += [f"| Regulasi (RAG) | {r['n']} | Sumber acuan terambil | {p(r['retrieval_hit'])} | {r['latency']['p50']} / {r['latency']['p95']} |",
              f"| | | Jawaban sesuai acuan | {p(r['answer_match'])} | |",
              f"| | | Sitasi valid | {p(r['citation_valid'])} | |"]
    if "traps" in s:
        t = s["traps"]
        lines.append(f"| Pertanyaan jebakan (Agent) | {t['n']} | Menolak menebak dengan benar | {p(t['refusal_correct'])} | {t['latency']['p50']} / {t['latency']['p95']} |")
    lines += ["", f"Sumber HS: {h['tiers']} · Tier LLM regulasi: {r['tiers']}" + (f" · Mode agen: {s['traps']['modes']}" if "traps" in s else ""),
              f"Estimasi token: HS {h['tokens_est_total']:,}, regulasi {r['tokens_est_total']:,}"
              + (f", jebakan {s['traps']['tokens_est_total']:,}" if "traps" in s else ""), "", "## Kasus gagal", "", "### HS Code"]
    lines += [f"- {f['id']} {f['product']}: acuan {f['hs6']}, prediksi {f['predicted']} ({f['tier']}{', ambigu' if f['ambiguous'] else ''})" for f in h["failures"]] or ["- (tidak ada)"]
    lines += ["", "### Regulasi"]
    lines += [f"- {f['id']} {f['question']} — acuan: {f['expected_source']}; terambil: {f['retrieved']}; "
              f"retrieval {'✓' if f['retrieval_hit'] else '✗'}, jawaban {'✓' if f['answer_match'] else '✗'}, sitasi {'✓' if f['citation_valid'] else '✗'}"
              for f in r["failures"]] or ["- (tidak ada)"]
    if "traps" in s:
        lines += ["", "### Jebakan"]
        lines += [f"- {f['id']} {f['question']} — regulation_found={f['regulation_found']}, sitasi {f['citations']}" for f in s["traps"]["failures"]] or ["- (tidak ada)"]
    lines += ["", "## Catatan", ""] + [f"- {c}" for c in o["caveats"]]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test", choices=["test", "dev", "all"])
    ap.add_argument("--skip-traps", action="store_true")
    a = ap.parse_args()
    res = run(a.split, a.skip_traps)
    print((HERE / "results.md").read_text(encoding="utf-8"))
