"""
HS Code Service — Real-time AI classification & FTA tariff preferentials logic.
Uses Gemini for WCO 6-digit classification; local keyword fallback when Gemini is unavailable.
Gemini-generated (non-database) records are labelled as unverified AI estimates.
"""
import json
import logging
from app.services.openai_fallback import gemini_with_fallback
import os
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

HS_CODE_DB_PATH = Path(__file__).parent / "hs_code_db.json"

_hs_code_db: Optional[dict] = None


def _load_hs_code_db() -> dict:
    global _hs_code_db
    if _hs_code_db is None:
        try:
            with open(HS_CODE_DB_PATH, "r", encoding="utf-8") as f:
                _hs_code_db = json.load(f)
            logger.info(f"Loaded HS Code Database: {len(_hs_code_db)} products mapped.")
        except Exception as e:
            logger.error(f"Failed to load hs_code_db.json: {e}")
            _hs_code_db = {}
    return _hs_code_db


_STOPWORDS = {"dan", "untuk", "the", "of", "non", "dengan", "yang", "atau", "utuh", "mentah", "kering"}


def _keyword_match(product_name: str, db: dict) -> Optional[str]:
    """
    Cocokkan nama produk ke entri hs_code_db.json lewat irisan kata (tanpa AI).
    Dipakai saat Gemini tidak tersedia. Return kunci 6 digit atau None.
    Seri: entri pertama di urutan DB yang menang (deterministik).
    """
    words = {w for w in re.findall(r"[a-z]+", product_name.lower()) if len(w) > 2 and w not in _STOPWORDS}
    best, best_score = None, 0
    for key, info in db.items():
        entry_words = {w for w in re.findall(r"[a-z]+", info.get("product", "").lower())
                       if len(w) > 2 and w not in _STOPWORDS}
        score = len(words & entry_words)
        if score > best_score:
            best, best_score = key, score
    return best


@gemini_with_fallback(json_mode=True, parse_json=True)
def _call_gemini_json(prompt: str) -> Optional[dict]:
    """Call gemini-3.0-flash-lite expecting a JSON response."""
    gemini_key = os.getenv("GEMINI_API_KEY")
    if not gemini_key:
        logger.warning("GEMINI_API_KEY not set — skipping Gemini call.")
        return None

    gemini_key = gemini_key.strip('"').strip("'")


    try:
        import requests
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent?key={gemini_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            }
        }
        response = requests.post(url, json=payload, timeout=20)
        response.raise_for_status()
        data = response.json()
        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
        raw_text = re.sub(r"```(?:json)?\s*|\s*```", "", raw_text).strip()
        return json.loads(raw_text)
    except Exception as e:
        logger.error(f"Gemini API JSON call failed: {e}")
        return None


def format_hs(code: str) -> str:
    """Rapikan kode ke format XXXX.XX[.XX] (model kadang mengembalikan '460219.10')."""
    d = re.sub(r"\D", "", str(code or ""))
    if len(d) < 6:
        return str(code or "")
    return f"{d[:4]}.{d[4:6]}" + (f".{d[6:8]}" if len(d) >= 8 else "")


def classify_product_hs_code(product_name: str) -> dict:
    """
    Classify a free-text product name into a standard HS code and get FTA results.
    
    Workflow:
      1. Use gemini-3.0-flash-lite to predict WCO 6-digit HS Code based on product name.
      2. If WCO 6-digit HS Code matches our local database, return the precise, verified record.
      3. Otherwise, use gemini-3.0-flash-lite to dynamically build a realistic 8-digit code, MFN, and FTA rates.
    """
    db = _load_hs_code_db()
    
    # ── Step 1: Klasifikasi WCO 6 digit secara INDEPENDEN ──
    # Sengaja TANPA daftar kode DB lokal: hint DB sebelumnya mendorong model "memaksakan" produk ke kode
    # yang ada di DB (bubuk kakao → 1801, keripik pisang → keripik singkong). DB hanya dipakai bila
    # hasil klasifikasi independen kebetulan sama persis (cek silang).
    prompt = f"""You are a customs classification expert applying the WCO Harmonized System 2022 and its
General Rules of Interpretation (GRI). Classify this Indonesian product description: "{product_name}".

Work step by step internally:
1. Identify the material/ingredient, processing state (fresh, dried, roasted, ground, frozen, cooked,
   fermented), and function/use of the product.
2. Pick the Chapter, then the 4-digit heading using heading texts and Section/Chapter Notes (GRI 1).
   Processed food preparations are usually Chapters 16-21, not the raw-material chapter.
   Articles are classified by what they are (e.g. bags/basketware, tableware, furniture, garments),
   not only by their material.
3. Pick the 6-digit subheading (GRI 6).

Return a JSON object:
  "hs_code_6_digit": "6 digits, e.g. '090121'"
  "heading_4_digit": "4 digits"
  "suggested_name": "clean product name in Indonesian"
  "reason": "1-2 sentences in Indonesian explaining heading and subheading choice"
  "confidence": number 0-1

Respond ONLY with valid JSON."""

    classification = _call_gemini_json(prompt)
    
    # Extract predicted WCO 6-digit code
    hscode_6 = ""
    if classification:
        hscode_6 = str(classification.get("hs_code_6_digit", "")).replace(".", "").strip()
        hscode_6 = re.sub(r"\D", "", hscode_6)[:6]

    # ── Step 1b: Gemini tidak tersedia → cocokkan kata kunci ke DB lokal ──
    keyword_hit = False
    if not hscode_6:
        hscode_6 = _keyword_match(product_name, db) or ""
        keyword_hit = bool(hscode_6)
        if keyword_hit:
            logger.info(f"HS Code Lookup: Gemini unavailable, keyword match → {hscode_6}")

    # ── Step 2: Local Database Lookup ──
    if hscode_6 and hscode_6 in db:
        logger.info(f"HS Code Lookup: Hit database for 6-digit prefix: {hscode_6}")
        record = db[hscode_6]
        # Include AI generated elements
        return {
            "product": record["product"],
            "hs_code": record["hs_code"],
            "description": record["description"],
            "chapter": record["chapter"],
            "mfn_tariff": record["mfn_tariff"],
            "fta_results": record["fta_results"],
            "best_fta": record["best_fta"],
            "best_saving": record["best_saving"],
            "reason": (
                "Dicocokkan lewat kata kunci karena AI tidak tersedia — pastikan jenis produk sesuai."
                if keyword_hit else (classification or {}).get("reason", "Klasifikasi terverifikasi sistem.")
            ),
            "data_source": (
                "hs_code_db.json (kecocokan kata kunci, perlu verifikasi)"
                if keyword_hit else "hs_code_db.json (kurasi internal, cocok dengan klasifikasi AI independen) — cek BTKI/INSW"
            ),
            "verification_note": record.get("verification_note"),
        }

    # ── Step 3: Dynamic AI Fallback (Gemini-generated record) ──
    logger.info(f"HS Code Lookup: Missing in database. Querying Gemini to generate dynamic rates for: {product_name} (predicted: {hscode_6})")
    
    # If Gemini couldn't map, we let it generate a complete Indonesian-specific 8-digit record
    fallback_prompt = f"""You are a customs consultant for Indonesian MSEs (UMKM).
Generate a realistic Indonesian 8-digit HS Code classification and custom tariff preference rates for the product: "{product_name}".
Independently predicted WCO 6-digit subheading: "{hscode_6 or 'Unknown'}". The 8-digit code MUST start with
these 6 digits when they are known; do not change the heading.

Provide:
1. A valid 8-digit HS code format (e.g. '1234.56.78').
2. Official product description in Indonesian (professional customs style).
3. The correct Harmonized System Chapter (e.g., 'Chapter 64 — Alas Kaki').
4. Estimated MFN (Most Favored Nation) tariff range (e.g., '10% - 15%').
5. A list of 2-4 applicable Free Trade Agreements (FTAs) that Indonesia participates in (e.g., ACFTA, IJEPA, AKFTA, IA-CEPA, RCEP, AANZFTA, AIFTA). For each, estimate the preferential tariff rate (often 0% or reduced) and calculated saving (e.g., in local currency per container/shipment).
6. The best FTA option and its potential saving description in Indonesian.

Return your response as a JSON object matching this schema:
{{
  "product": "clean product name in Indonesian",
  "hs_code": "8-digit HS code (e.g., '6403.91.90')",
  "description": "official-sounding Indonesian customs description",
  "chapter": "Chapter XX — [Chapter Name]",
  "mfn_tariff": "tariff range (e.g., '15%')",
  "fta_results": [
    {{
      "agreement": "Agreement Name (e.g., 'ACFTA (Tiongkok)')",
      "tariff": "percentage (e.g., '0%')",
      "saving": "saving description in Indonesian",
      "status": "status (e.g., 'Berlaku (Form E)')"
    }}
  ],
  "best_fta": "best FTA agreement name",
  "best_saving": "saving summary in Indonesian (e.g., 'Tarif preferensi 0% dengan Form E')"
}}

Respond ONLY with valid JSON."""

    dynamic_record = _call_gemini_json(fallback_prompt)
    if dynamic_record:
        # Validate critical fields are present
        required_keys = ["product", "hs_code", "description", "chapter", "mfn_tariff", "fta_results", "best_fta", "best_saving"]
        if all(k in dynamic_record for k in required_keys):
            dynamic_record["reason"] = classification.get("reason", "Hasil klasifikasi dinamis AI.") if classification else "Klasifikasi otomatis AI."
            got6 = re.sub(r"\D", "", str(dynamic_record.get("hs_code", "")))[:6]
            if len(hscode_6) == 6 and got6 != hscode_6:
                # Jangan biarkan langkah 8 digit mengubah subpos hasil klasifikasi; tampilkan 6 digit saja.
                dynamic_record["hs_code"] = f"{hscode_6[:4]}.{hscode_6[4:]}"
            else:
                dynamic_record["hs_code"] = format_hs(dynamic_record.get("hs_code", ""))
            # Kode & tarif di sini DIBUAT oleh Gemini, bukan dari database resmi → wajib diberi label jujur.
            dynamic_record["data_source"] = "Estimasi AI (Gemini/OpenAI) — belum terverifikasi, cek BTKI/INSW"
            return dynamic_record

    # ── Step 4: True Hardcoded Fallback (in case API is completely offline/fails) ──
    logger.warning("Dynamic AI classification failed completely. Returning hardcoded placeholder.")
    return {
        "product": product_name,
        "hs_code": "0000.00.00",
        "description": "Klasifikasi sistem gagal. Silakan masukkan deskripsi produk yang lebih spesifik.",
        "chapter": "Klasifikasi memerlukan data lebih detail",
        "mfn_tariff": "5-30%",
        "fta_results": [
            {"agreement": "ACFTA (Tiongkok)", "tariff": "0-5%", "saving": "Bervariasi", "status": "Perlu Verifikasi"},
            {"agreement": "IJEPA (Jepang)", "tariff": "0-8%", "saving": "Bervariasi", "status": "Perlu Verifikasi"}
        ],
        "best_fta": "ACFTA atau IJEPA",
        "best_saving": "Tarif preferensial bervariasi tergantung kesepakatan FTA",
        "reason": "Gagal terhubung dengan mesin klasifikasi AI.",
        "data_source": "System Offline Fallback"
    }
