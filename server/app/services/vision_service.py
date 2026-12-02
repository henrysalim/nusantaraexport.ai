"""
Vision Service — foto produk → HS Code + audit kemasan, dan konsep kemasan ideal.

1. analyze_product(): Gemini (input gambar, output JSON terstruktur) membaca produk & label,
   lalu HS Code divalidasi lewat hscode_service dan aturan negara tujuan lewat packaging_service.
   Tanpa foto → cukup deskripsi teks (UMKM yang belum punya kemasan).
2. build_packaging_spec(): spesifikasi kemasan terstruktur dari checklist aturan negara tujuan
   (Gemini, fallback rule-based). Setiap elemen punya alasan + sumber aturan dari checklist.
3. generate_mockups(): prompt gambar dibangun DETERMINISTIK dari spesifikasi (teks pada mockup
   = teks di spesifikasi), lalu dikirim ke model gambar GPT (OPENAI_IMAGE_MODEL), cadangan Gemini (GEMINI_IMAGE_MODEL).
   Gagal → spesifikasi + checklist tanpa gambar.
"""
import base64
import json
import logging
import os
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional

import requests
from pydantic import BaseModel

from app.services.ai_metadata_service import build_ai_metadata, log_inference
from app.services.mock_data import COUNTRY_NAMES
from app.services.packaging_service import (
    analyze_packaging_image,
    build_checklist,
    calculate_compliance_score,
    merge_checklist_with_vision,
)

logger = logging.getLogger(__name__)

AI_DISCLAIMER = ("Ilustrasi konsep AI, bukan desain final. Teks pada gambar dapat salah; "
                 "verifikasi dengan percetakan dan regulasi resmi.")
HUMAN_REVIEW_THRESHOLD = 0.6
_GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _key() -> str:
    return os.getenv("GEMINI_API_KEY", "").strip().strip('"').strip("'")


def _text_model() -> str:
    return os.getenv("GEMINI_VISION_MODEL") or os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"


def _image_model() -> str:
    return os.getenv("GEMINI_IMAGE_MODEL") or "gemini-3.1-flash-image"


def concept_dir() -> str:
    from app.services.pdf_service import EXPORT_DIR
    d = os.path.join(EXPORT_DIR, "concepts")
    os.makedirs(d, exist_ok=True)
    return d


def _gemini(model: str, parts: list, gen_config: dict, timeout: int = 60) -> dict:
    resp = requests.post(_GEMINI_URL.format(model=model), headers={"x-goog-api-key": _key()},
                         json={"contents": [{"role": "user", "parts": parts}], "generationConfig": gen_config},
                         timeout=timeout)
    resp.raise_for_status()
    return resp.json()


def _gemini_json(parts: list, schema: dict) -> Optional[dict]:
    result = _gemini_json_only(parts, schema)
    if result is not None:
        return result
    # Fallback OpenAI: kirim teks + gambar yang sama, minta JSON dengan kunci skema
    from app.services import openai_fallback
    text = " ".join(p["text"] for p in parts if "text" in p)
    images = [{"base64": p["inlineData"]["data"], "mime_type": p["inlineData"]["mimeType"]}
              for p in parts if "inlineData" in p]
    out = openai_fallback.complete(
        f"{text}\n\nKembalikan JSON dengan kunci berikut (skema): {json.dumps(schema.get('properties', {}))}",
        json_mode=True, max_tokens=2000, images=images or None)
    try:
        return json.loads(out) if out else None
    except Exception:
        return None


def _gemini_json_only(parts: list, schema: dict) -> Optional[dict]:
    if not _key():
        return None
    try:
        data = _gemini(_text_model(), parts, {"temperature": 0.1, "responseMimeType": "application/json",
                                              "responseSchema": schema})
        raw = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        return json.loads(raw)
    except Exception as e:
        logger.warning(f"Vision JSON call failed: {e}")
        return None


def _dest(code: str) -> str:
    code = (code or "us").strip().lower()
    for k, v in COUNTRY_NAMES.items():
        if code == v.lower():
            return k
    return code


# ──────────────────────────────────────────────────────────────────────────────
# 1. Analisis produk
# ──────────────────────────────────────────────────────────────────────────────
ANALYSIS_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "jenis_produk": {"type": "STRING"},
        "bahan": {"type": "ARRAY", "items": {"type": "STRING"}},
        "teks_label_terbaca": {"type": "ARRAY", "items": {"type": "STRING"}},
        "bahasa_label": {"type": "ARRAY", "items": {"type": "STRING"}},
        "berat_bersih": {"type": "STRING"},
        "perkiraan_hs_code": {"type": "STRING"},
        "keyakinan_hs": {"type": "NUMBER"},
        "alasan_hs": {"type": "STRING"},
        "punya_kemasan": {"type": "BOOLEAN"},
    },
    "required": ["jenis_produk", "perkiraan_hs_code", "keyakinan_hs"],
}


def analyze_product(images: List[dict], description: str, destination: str, user_id: Optional[str]) -> dict:
    """images: [{"base64","mime_type"}]. Minimal salah satu dari images / description."""
    dest = _dest(destination)
    dest_name = COUNTRY_NAMES.get(dest, dest.upper())
    mode = "gemini"

    prompt = (
        "Anda auditor ekspor. Identifikasi produk dari foto/deskripsi berikut. "
        "Hanya laporkan teks label yang benar-benar terbaca di foto (jangan menebak). "
        "Beri perkiraan HS Code 6 digit dan keyakinan 0-1 (rendah bila ragu).\n"
        f"Negara tujuan: {dest_name}\nDeskripsi pengguna: {description or '-'}"
    )
    parts = [{"inlineData": {"mimeType": i["mime_type"], "data": i["base64"]}} for i in images]
    parts.append({"text": prompt})
    det = _gemini_json(parts, ANALYSIS_SCHEMA)
    if not det:
        mode = "rule_based"
        det = {"jenis_produk": description or "produk", "perkiraan_hs_code": "", "keyakinan_hs": 0.0,
               "teks_label_terbaca": [], "bahasa_label": [], "bahan": [], "punya_kemasan": bool(images)}

    product = det.get("jenis_produk") or description or "produk"

    # ── Validasi HS Code lewat hscode_service ──
    from app.services.hscode_service import classify_product_hs_code
    hs = classify_product_hs_code(product)
    hs_code = hs.get("hs_code") if not str(hs.get("hs_code", "")).startswith("0000") else None
    vision_hs = re.sub(r"\D", "", det.get("perkiraan_hs_code") or "")
    hs_match = bool(hs_code and vision_hs and re.sub(r"\D", "", hs_code)[:4] == vision_hs[:4])
    conf = float(det.get("keyakinan_hs") or 0)
    if hs_code and vision_hs and not hs_match:
        conf = min(conf, 0.5)  # dua sumber tidak sepakat → turunkan keyakinan

    # ── Audit kemasan vs aturan negara tujuan ──
    checklist = build_checklist(dest, product)
    vision_summary = ""
    if images:
        detections = analyze_packaging_image(images, dest, product, checklist)
        checklist, vision_summary = merge_checklist_with_vision(checklist, detections)
    else:
        for item in checklist:
            item["status"] = "fail"  # belum ada kemasan → semua elemen wajib belum terpenuhi
    score = calculate_compliance_score(checklist)
    findings = [{"item": i["label"], "status": i["status"], "note": i.get("note"),
                 "regulation_ref": i.get("regulation_ref"), "required": i.get("required", False)}
                for i in checklist]
    missing = [f["item"] for f in findings if f["status"] != "pass" and f["required"]]
    critical = sum(1 for f in findings if f["status"] == "fail" and f["required"])

    meta = build_ai_metadata(tier="gemini_flash" if mode == "gemini" else "rule_based",
                             model=_text_model() if mode == "gemini" else "rule-based",
                             finish_reason="STOP", response_time_ms=0, thinking_steps=[],
                             data_sources=["Gemini Vision", "hscode_service", "packaging_regulations.json"])
    log_inference("vision_analyze", meta, has_image=bool(images))

    result = {
        "analysis_id": meta["inference_id"],
        "destination": dest, "destination_name": dest_name,
        "has_packaging": bool(images) and det.get("punya_kemasan", True),
        "product": product, "materials": det.get("bahan") or [],
        "label_text_read": det.get("teks_label_terbaca") or [],
        "label_languages": det.get("bahasa_label") or [],
        "net_weight": det.get("berat_bersih"),
        "hs": {"code": hs_code or (det.get("perkiraan_hs_code") or None), "description": hs.get("description"),
               "vision_guess": det.get("perkiraan_hs_code"), "confidence": round(conf, 2),
               "sources_agree": hs_match, "reason": det.get("alasan_hs"), "data_source": hs.get("data_source"),
               "needs_human_review": conf < HUMAN_REVIEW_THRESHOLD},
        "packaging": {"score": score, "findings": findings, "missing_required": missing,
                      "critical_findings": critical, "vision_summary": vision_summary},
        "needs_concept": (not images) or critical > 0 or bool(missing),
        "mode": mode, "ai_metadata": meta,
    }
    from app.services.journey_service import next_action_for_user, record_step
    if result["hs"]["code"]:
        record_step(user_id, "hs_code", "selesai", result_ref=result["analysis_id"],
                    result={"hs_code": result["hs"]["code"], "confidence": result["hs"]["confidence"],
                            "needs_human_review": result["hs"]["needs_human_review"]}, product_name=product)
    record_step(user_id, "kemasan_label", "selesai" if critical == 0 and images else "berjalan",
                result_ref=result["analysis_id"], result={"score": score, "critical_findings": critical,
                                                          "missing": missing[:6]}, product_name=product)
    _save("analysis", result["analysis_id"], user_id, result, product, dest,
          result["hs"]["code"], conf, result["hs"]["needs_human_review"], critical, score)
    result["next_best_action"] = next_action_for_user(user_id, product)
    return result


# ──────────────────────────────────────────────────────────────────────────────
# 2. Spesifikasi kemasan
# ──────────────────────────────────────────────────────────────────────────────
class LabelElement(BaseModel):
    element: str
    text: str
    reason: str = ""
    source: str = ""


class PanelLayout(BaseModel):
    panel: str
    contents: List[str] = []


class PackagingSpec(BaseModel):
    product_name: str
    packaging_type: str
    material: str
    net_weight: str
    label_language: str
    label_elements: List[LabelElement]
    panel_layout: List[PanelLayout]
    handling_symbols: List[str] = []
    notes: List[str] = []


SPEC_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "packaging_type": {"type": "STRING"}, "material": {"type": "STRING"},
        "label_language": {"type": "STRING"},
        "label_elements": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "element": {"type": "STRING"}, "text": {"type": "STRING"},
            "reason": {"type": "STRING"}, "source": {"type": "STRING"}},
            "required": ["element", "text", "reason", "source"]}},
        "panel_layout": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "panel": {"type": "STRING"}, "contents": {"type": "ARRAY", "items": {"type": "STRING"}}},
            "required": ["panel", "contents"]}},
        "handling_symbols": {"type": "ARRAY", "items": {"type": "STRING"}},
        "notes": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["packaging_type", "material", "label_language", "label_elements", "panel_layout"],
}

_LANG = {"de": "English + German", "jp": "English + Japanese", "cn": "English + Chinese", "kr": "English + Korean",
         "nl": "English + Dutch"}


def _rule_based_spec(product: str, net_weight: str, dest: str, required: list) -> PackagingSpec:
    elements = [LabelElement(element="Nama produk", text=product, reason="Identitas produk", source="Umum"),
                LabelElement(element="Negara asal", text="Product of Indonesia",
                             reason="Wajib mencantumkan negara asal", source="WTO Rules of Origin"),
                LabelElement(element="Berat bersih", text=net_weight, reason="Wajib di label", source="Umum")]
    for r in required:
        elements.append(LabelElement(element=r["label"], text="[isi sesuai produk]", reason=r.get("note") or "",
                                     source=r.get("regulation_ref") or ""))
    return PackagingSpec(
        product_name=product, packaging_type="Standing pouch dengan zip lock", material="Aluminium foil laminasi",
        net_weight=net_weight, label_language=_LANG.get(dest, "English"), label_elements=elements,
        panel_layout=[PanelLayout(panel="Depan", contents=[product, net_weight, "Product of Indonesia"]),
                      PanelLayout(panel="Belakang", contents=[e.element for e in elements[3:]] or ["Informasi wajib"])],
        notes=["Spesifikasi dasar (AI tidak tersedia). Lengkapi isian bertanda [ ]."])


def build_packaging_spec(product: str, destination: str, net_weight: str = "", brand: str = "",
                         analysis: Optional[dict] = None) -> PackagingSpec:
    dest = _dest(destination)
    dest_name = COUNTRY_NAMES.get(dest, dest.upper())
    net_weight = net_weight or (analysis or {}).get("net_weight") or "[isi berat bersih]"
    checklist = build_checklist(dest, product)
    required = [{"label": i["label"], "note": i.get("note"), "regulation_ref": i.get("regulation_ref")}
                for i in checklist if i.get("required")]
    missing = (analysis or {}).get("packaging", {}).get("missing_required") or []

    prompt = (
        f"Susun spesifikasi kemasan ekspor untuk produk '{product}' (merek: {brand or '-'}) ke {dest_name}.\n"
        f"Berat bersih: {net_weight}. Elemen yang masih kurang dari audit: {missing or '-'}.\n"
        f"Aturan wajib (gunakan HANYA ini sebagai 'source', salin regulation_ref apa adanya):\n"
        f"{json.dumps(required, ensure_ascii=False)}\n"
        "Aturan: teks label nama produk dan berat harus persis seperti di atas. Untuk data yang tidak diketahui "
        "(tanggal kedaluwarsa, nomor izin, alamat produsen) tulis placeholder dalam kurung siku, mis. "
        "'[isi nomor izin]'. Jangan mengarang nomor izin, sertifikat, atau angka gizi."
    )
    det = _gemini_json([{"text": prompt}], SPEC_SCHEMA)
    if not det:
        return _rule_based_spec(product, net_weight, dest, required)
    try:
        spec = PackagingSpec(product_name=product, net_weight=net_weight, **{
            k: det.get(k) or ([] if k in ("label_elements", "panel_layout", "handling_symbols", "notes") else "")
            for k in ("packaging_type", "material", "label_language", "label_elements", "panel_layout",
                      "handling_symbols", "notes")})
    except Exception as e:
        logger.warning(f"Spec tidak valid, fallback rule-based: {e}")
        return _rule_based_spec(product, net_weight, dest, required)
    # Paksa teks inti tetap sesuai input (bukan karangan model)
    core = {"nama produk": product, "berat bersih": net_weight}
    for el in spec.label_elements:
        for k, v in core.items():
            if k in el.element.lower():
                el.text = v
    if not any("indonesia" in el.text.lower() for el in spec.label_elements):
        spec.label_elements.insert(1, LabelElement(element="Negara asal", text="Product of Indonesia",
                                                   reason="Wajib mencantumkan negara asal", source="WTO Rules of Origin"))
    return spec


# ──────────────────────────────────────────────────────────────────────────────
# 3. Mockup gambar
# ──────────────────────────────────────────────────────────────────────────────
_VIEWS = ["front view", "back view showing the information panel", "three-quarter angle view on a plain background"]


def build_image_prompt(spec: PackagingSpec, view: str = _VIEWS[0], brand: str = "") -> str:
    """Prompt gambar deterministik. Semua teks di mockup berasal dari spesifikasi."""
    texts = [f'"{e.text}"' for e in spec.label_elements if e.text and not e.text.startswith("[")][:8]
    return (
        f"Photorealistic product packaging mockup, {view}. Packaging: {spec.packaging_type}, "
        f"material {spec.material}. Product: {spec.product_name}"
        f"{f', brand {brand}' if brand else ''}. Clean professional export-ready label design in "
        f"{spec.label_language}. The label must show exactly these texts and no other words: "
        f"{', '.join(texts)}. Studio lighting, white background, no people, no watermark."
    )


def _save_image(data: bytes, concept_id: str, idx: int, ext: str) -> str:
    name = f"{concept_id}_{idx}.{ext}"
    with open(os.path.join(concept_dir(), name), "wb") as f:
        f.write(data)
    return name


def _generate_one(prompt: str, concept_id: str, idx: int) -> Optional[str]:
    """Mockup kemasan: GPT (OPENAI_IMAGE_MODEL) sebagai model utama, Gemini image sebagai cadangan.
    Urutan ini khusus gambar; urutan tier teks (Gemini → OpenAI → rule-based) tidak berubah."""
    from app.services import openai_fallback
    png = openai_fallback.generate_image(prompt)
    if png:
        return _save_image(png, concept_id, idx, "png")
    if not _key():
        return None
    try:
        data = _gemini(_image_model(), [{"text": prompt}],
                       {"responseModalities": ["TEXT", "IMAGE"], "temperature": 0.4}, timeout=90)
        for p in data["candidates"][0]["content"]["parts"]:
            inline = p.get("inlineData") or p.get("inline_data")
            if inline and inline.get("data"):
                ext = "png" if "png" in inline.get("mimeType", "image/png") else "jpg"
                return _save_image(base64.b64decode(inline["data"]), concept_id, idx, ext)
    except Exception as e:
        logger.warning(f"Image generation failed ({_image_model()}): {type(e).__name__}")
    return None


def generate_mockups(spec: PackagingSpec, n: int, brand: str = "") -> tuple:
    """Return (concept_id, [filenames], [prompts]). Daftar file kosong bila model gagal."""
    concept_id = str(uuid.uuid4())
    n = max(1, min(3, n))
    prompts = [build_image_prompt(spec, _VIEWS[i], brand) for i in range(n)]
    from app.services import openai_fallback
    if not _key() and not openai_fallback.available():
        return concept_id, [], prompts
    with ThreadPoolExecutor(max_workers=n) as pool:
        files = list(pool.map(lambda a: _generate_one(a[1], concept_id, a[0]), enumerate(prompts)))
    return concept_id, [f for f in files if f], prompts


def compliance_checklist(spec: PackagingSpec, destination: str, product: str) -> list:
    """Checklist aturan wajib vs elemen di spesifikasi."""
    labels = " ".join(f"{e.element} {e.text}".lower() for e in spec.label_elements)
    out = []
    for item in build_checklist(_dest(destination), product):
        if not item.get("required"):
            continue
        key_words = [w for w in re.findall(r"[a-z]+", item["label"].lower()) if len(w) > 3]
        covered = any(w in labels for w in key_words)
        out.append({"item": item["label"], "covered": covered, "regulation_ref": item.get("regulation_ref")})
    return out


# ──────────────────────────────────────────────────────────────────────────────
# Persistence
# ──────────────────────────────────────────────────────────────────────────────
def _save(kind, rid, user_id, result, product, dest, hs_code=None, conf=None, needs_review=True,
          critical=0, score=None):
    try:
        from app.config.db_config import execute_query
        execute_query(
            """INSERT INTO vision_analyses (id, user_id, kind, product, destination, hs_code, hs_confidence,
                   needs_human_review, critical_findings, compliance_score, result_json)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING""",
            (rid, user_id, kind, product, dest, hs_code, conf, needs_review, critical, score,
             json.dumps(result, ensure_ascii=False, default=str)))
    except Exception as e:
        logger.warning(f"vision_analyses save failed (non-critical): {e}")
    from app.config.redis_config import set_cache
    set_cache(f"vision:{rid}", json.dumps(result, ensure_ascii=False, default=str), expire=7 * 86400)


def save_concept(concept_id: str, user_id: Optional[str], result: dict, product: str, dest: str):
    _save("concept", concept_id, user_id, result, product, dest)


def load_record(rid: str) -> Optional[dict]:
    from app.config.redis_config import get_cache
    cached = get_cache(f"vision:{rid}")
    if cached:
        return json.loads(cached)
    try:
        from app.config.db_config import execute_query
        rows = execute_query("SELECT result_json FROM vision_analyses WHERE id = %s", (rid,), fetch=True)
        if rows:
            r = rows[0]["result_json"]
            return r if isinstance(r, dict) else json.loads(r)
    except Exception as e:
        logger.warning(f"vision load failed: {e}")
    return None
