"""
OpenAI fallback — dipakai otomatis bila panggilan Gemini gagal (429 kuota, 5xx, timeout, key kosong).

Urutan tier sekarang: Gemini → OpenAI (OPENAI_MODEL, model hemat) → rule-based.
Tier dicatat sebagai "backup_llm" di ai_metadata / ai_inference_logs.

Env:
  OPENAI_API_KEY   — wajib agar fallback aktif (tanpa key → langsung ke rule-based)
  OPENAI_MODEL     — default "gpt-5-mini"; cek nama yang tersedia via GET https://api.openai.com/v1/models
  OPENAI_TIMEOUT   — detik, default 40
"""
import functools
import logging
import os
from typing import List, Optional

import requests

logger = logging.getLogger(__name__)

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
TIER = "backup_llm"


def _key() -> str:
    return os.getenv("OPENAI_API_KEY", "").strip().strip('"').strip("'")


def model_name() -> str:
    return os.getenv("OPENAI_MODEL") or "gpt-5-mini"


def available() -> bool:
    return bool(_key())


def complete(prompt: str, system: str = "", json_mode: bool = False, max_tokens: int = 1500,
             images: Optional[List[dict]] = None, temperature: float = 0.2) -> Optional[str]:
    """
    Satu panggilan Chat Completions. Return teks jawaban atau None bila gagal.
    images: [{"base64","mime_type"}] (opsional, untuk analisis foto).
    """
    if not available():
        return None
    model = model_name()
    content = [{"type": "text", "text": prompt}]
    for img in images or []:
        content.append({"type": "image_url",
                        "image_url": {"url": f"data:{img['mime_type']};base64,{img['base64']}"}})
    messages = []
    if system or json_mode:
        sys_text = system or ""
        if json_mode and "json" not in sys_text.lower():
            sys_text = (sys_text + "\nRespond ONLY with valid JSON.").strip()
        messages.append({"role": "system", "content": sys_text})
    messages.append({"role": "user", "content": content if images else prompt})

    body = {"model": model, "messages": messages, "max_completion_tokens": max_tokens}
    # Model reasoning (gpt-5*, o*) hanya menerima temperature default
    if model.startswith("gpt-5") or model.startswith("o"):
        # Model reasoning: tanpa ini token habis untuk "berpikir" dan jawaban kosong
        body["reasoning_effort"] = os.getenv("OPENAI_REASONING_EFFORT", "minimal")
        body["max_completion_tokens"] = max_tokens + 1000
    else:
        body["temperature"] = temperature
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    try:
        resp = requests.post(OPENAI_URL, headers={"Authorization": f"Bearer {_key()}"}, json=body,
                             timeout=int(os.getenv("OPENAI_TIMEOUT", "40")))
        if resp.status_code >= 400:
            logger.warning(f"OpenAI fallback HTTP {resp.status_code}: {resp.text[:200]}")
            return None
        text = (resp.json()["choices"][0]["message"].get("content") or "").strip()
        if text:
            logger.info(f"✅ Response dari OpenAI fallback ({model})")
        return text or None
    except Exception as e:
        logger.warning(f"OpenAI fallback failed: {type(e).__name__}")
        return None


def generate_image(prompt: str) -> Optional[bytes]:
    """Fallback gambar (mockup kemasan) via OPENAI_IMAGE_MODEL (default gpt-image-1-mini). PNG bytes atau None."""
    if not available():
        return None
    import base64
    try:
        resp = requests.post("https://api.openai.com/v1/images/generations",
                             headers={"Authorization": f"Bearer {_key()}"}, timeout=120,
                             json={"model": os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1-mini"), "prompt": prompt,
                                   "size": "1024x1024", "n": 1, "quality": os.getenv("OPENAI_IMAGE_QUALITY", "low")})
        if resp.status_code >= 400:
            logger.warning(f"OpenAI image HTTP {resp.status_code}: {resp.text[:200]}")
            return None
        b64 = resp.json()["data"][0].get("b64_json")
        return base64.b64decode(b64) if b64 else None
    except Exception as e:
        logger.warning(f"OpenAI image failed: {type(e).__name__}")
        return None


def gemini_with_fallback(json_mode: bool = True, parse_json: bool = False):
    """
    Decorator untuk helper `_call_gemini(prompt, ...)` yang mengembalikan None saat gagal.
    Bila Gemini mengembalikan None → prompt yang sama dikirim ke OpenAI.
    parse_json=True → hasil OpenAI di-json.loads (untuk helper yang mengembalikan dict).
    """
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(prompt, *args, **kwargs):
            result = fn(prompt, *args, **kwargs)
            if result is not None:
                return result
            jm = kwargs.get("json_mode", json_mode)
            max_tokens = kwargs.get("max_tokens") or (args[0] if args and isinstance(args[0], int) else 1500)
            text = complete(prompt, json_mode=jm, max_tokens=max(int(max_tokens), 800))
            if text is None or not parse_json:
                return text
            import json
            try:
                return json.loads(text)
            except Exception:
                return None
        return wrapper
    return deco
