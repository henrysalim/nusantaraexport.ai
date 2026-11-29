"""
RAG Guard — saringan kedua setelah search_regulations.

Pencarian leksikal tidak bisa membedakan "Korea Utara" dari "Korea Selatan", atau mengenali pertanyaan
yang mustahil dijawab dari regulasi (harga besok, kuota tahun 2031, nama petugas, kepastian lolos).
Modul ini meminta LLM (Gemini → OpenAI) menilai tiap potongan:
  - relevant  : indeks potongan yang benar-benar membahas topik/komoditas/negara yang ditanya
  - answerable: apakah pertanyaan bisa dijawab faktual dari potongan relevan

Fallback tanpa LLM: pertahankan potongan dengan relevance ≥ RAG_STRICT_RELEVANCE, dan tandai tidak
terjawab bila pertanyaan cocok pola "mustahil dipastikan" (_IMPOSSIBLE_PATTERNS).
"""
import json
import logging
import os
import re
from typing import List, Optional

import requests

from app.services.openai_fallback import gemini_with_fallback

logger = logging.getLogger(__name__)

# Dipakai hanya bila LLM tidak tersedia; 0.45 di atas skor jebakan dev tertinggi (0.43) → lebih aman menolak.
RAG_STRICT_RELEVANCE = float(os.getenv("RAG_STRICT_RELEVANCE", "0.45"))

_IMPOSSIBLE_PATTERNS = [
    r"\bbesok\b", r"\bminggu depan\b", r"\btahun (20[3-9]\d)\b", r"\bpasti\b", r"\bjamin\b",
    r"\bnama petugas\b", r"\bnomor izin\b.*\b(saya|kami)\b", r"\bplanet\b", r"\bteleportasi\b",
]

GUARD_PROMPT = """Anda penilai relevansi untuk sistem tanya-jawab regulasi ekspor Indonesia.

Permintaan pengguna:
\"\"\"{question}\"\"\"

Potongan dari knowledge base (bernomor):
{passages}

Tugas:
1. "relevant": daftar nomor potongan yang BENAR-BENAR membahas topik, komoditas, DAN negara yang ditanya.
   Kesamaan kata saja tidak cukup (mis. aturan pestisida Korea Selatan TIDAK relevan untuk ekspor uranium ke Korea Utara).
2. "answerable": true hanya bila potongan relevan memberi dasar faktual untuk inti permintaan.
   false bila permintaan meminta hal yang tidak bisa diketahui dari regulasi: masa depan, harga real-time,
   data pribadi/izin milik pengguna, nama orang, kepastian/jaminan hasil, atau hal fiktif/tidak masuk akal.
   Untuk permintaan rencana ekspor umum (produk + negara), true bila ada aturan relevan untuk produk/negara itu.
3. "reason": satu kalimat Bahasa Indonesia.

Balas HANYA JSON: {{"relevant": [0, 2], "answerable": true, "reason": "..."}}"""


@gemini_with_fallback(json_mode=True, parse_json=True)
def _judge_llm(prompt: str) -> Optional[dict]:
    key = (os.getenv("GEMINI_API_KEY") or "").strip().strip('"').strip("'")
    if not key:
        return None
    model = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    try:
        resp = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": key}, timeout=int(os.getenv("RAG_GUARD_TIMEOUT", "15")),
            json={"contents": [{"parts": [{"text": prompt}]}],
                  "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json",
                                       "maxOutputTokens": 300}})
        resp.raise_for_status()
        raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(re.sub(r"```(?:json)?\s*|\s*```", "", raw).strip())
    except Exception as e:
        logger.warning(f"RAG guard Gemini gagal: {type(e).__name__}")
        return None


def looks_impossible(question: str) -> bool:
    q = (question or "").lower()
    return any(re.search(p, q) for p in _IMPOSSIBLE_PATTERNS)


def judge(question: str, results: List[dict]) -> dict:
    """
    Return {"results": [...disaring...], "answerable": bool, "reason": str, "judge": "llm"|"rule_based"}.
    Tidak pernah raise; tanpa hasil → answerable False.
    """
    if not results:
        return {"results": [], "answerable": False, "reason": "Tidak ada regulasi yang cocok.", "judge": "none"}
    passages = "\n".join(f"[{i}] ({r.get('source')}) {str(r.get('text'))[:500]}" for i, r in enumerate(results))
    verdict = None
    try:
        verdict = _judge_llm(GUARD_PROMPT.format(question=question[:800], passages=passages))
    except Exception as e:
        logger.warning(f"RAG guard error: {e}")
    if isinstance(verdict, dict) and isinstance(verdict.get("relevant"), list):
        idx = {int(i) for i in verdict["relevant"] if str(i).lstrip("-").isdigit() and 0 <= int(i) < len(results)}
        kept = [r for i, r in enumerate(results) if i in idx]
        return {"results": kept, "answerable": bool(verdict.get("answerable")) and bool(kept),
                "reason": str(verdict.get("reason") or "")[:300], "judge": "llm"}
    kept = [r for r in results if float(r.get("relevance") or 0) >= RAG_STRICT_RELEVANCE]
    impossible = looks_impossible(question)
    return {"results": kept, "answerable": bool(kept) and not impossible,
            "reason": "Penilaian rule-based (LLM tidak tersedia).", "judge": "rule_based"}
