"""
WhatsApp voice note → teks → Export Agent → balasan ringkas.

- download_media(): hanya domain Fonnte (FONNTE_MEDIA_HOSTS), maks WA_MAX_AUDIO_MB, timeout 15 dtk.
- transcribe(): Gemini (input audio) → fallback OpenAI (OPENAI_TRANSCRIBE_MODEL).
- agent_reply(): jalankan Export Agent dan ringkas ke ≤ 1000 karakter (daftar langkah).
"""
import base64
import logging
import os
from typing import Optional
from urllib.parse import urlparse

import requests

logger = logging.getLogger(__name__)

MAX_REPLY_CHARS = 1000


class MediaError(Exception):
    """Media ditolak (domain/ukuran/format) — pesan aman untuk pengguna."""


def _allowed_hosts() -> list:
    return [h.strip().lower() for h in os.getenv("FONNTE_MEDIA_HOSTS", "fonnte.com").split(",") if h.strip()]


def _max_bytes() -> int:
    return int(float(os.getenv("WA_MAX_AUDIO_MB", "10")) * 1024 * 1024)


def download_media(url: str) -> tuple:
    """Return (bytes, mime). Raise MediaError bila ditolak."""
    u = urlparse(url or "")
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not any(host == h or host.endswith("." + h) for h in _allowed_hosts()):
        raise MediaError("Sumber file tidak dikenali.")
    try:
        with requests.get(url, stream=True, timeout=15) as r:
            r.raise_for_status()
            if int(r.headers.get("content-length") or 0) > _max_bytes():
                raise MediaError("Voice note terlalu besar.")
            buf = bytearray()
            for chunk in r.iter_content(64 * 1024):
                buf += chunk
                if len(buf) > _max_bytes():
                    raise MediaError("Voice note terlalu besar.")
            mime = (r.headers.get("content-type") or "audio/ogg").split(";")[0]
    except MediaError:
        raise
    except Exception as e:
        logger.warning(f"Download media gagal: {type(e).__name__}")
        raise MediaError("Voice note tidak bisa diunduh.")
    if not mime.startswith("audio/") and mime != "application/octet-stream":
        raise MediaError("Format file bukan audio.")
    return bytes(buf), (mime if mime.startswith("audio/") else "audio/ogg")


def transcribe(audio: bytes, mime: str) -> Optional[str]:
    key = os.getenv("GEMINI_API_KEY", "").strip().strip('"')
    if key:
        try:
            model = os.getenv("GEMINI_AUDIO_MODEL") or os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key}, timeout=45,
                json={"contents": [{"parts": [
                    {"inlineData": {"mimeType": mime, "data": base64.b64encode(audio).decode()}},
                    {"text": "Transkripsikan voice note ini apa adanya ke teks Bahasa Indonesia. "
                             "Kembalikan HANYA teks transkripsi, tanpa komentar."}]}],
                      "generationConfig": {"temperature": 0}})
            r.raise_for_status()
            text = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"]).strip()
            if text:
                return text
        except Exception as e:
            logger.warning(f"Gemini transkripsi gagal: {type(e).__name__}")
    okey = os.getenv("OPENAI_API_KEY", "").strip().strip('"')
    if okey:
        try:
            ext = {"audio/ogg": "ogg", "audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/wav": "wav"}.get(mime, "ogg")
            r = requests.post("https://api.openai.com/v1/audio/transcriptions",
                              headers={"Authorization": f"Bearer {okey}"}, timeout=45,
                              data={"model": os.getenv("OPENAI_TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe"),
                                    "language": "id"},
                              files={"file": (f"voice.{ext}", audio, mime)})
            r.raise_for_status()
            return (r.json().get("text") or "").strip() or None
        except Exception as e:
            logger.warning(f"OpenAI transkripsi gagal: {type(e).__name__}")
    return None


def format_plan_for_wa(plan: dict, transcript: str) -> str:
    lines = [f'🎙️ _"{transcript[:120]}"_', "", f"*Rencana ekspor:* {plan.get('summary', '')[:280]}"]
    hs = plan.get("hs_code") or {}
    if hs.get("code"):
        lines.append(f"HS Code: *{hs['code']}*" + (" (perlu verifikasi)" if hs.get("needs_verification") else ""))
    lines.append("")
    for s in (plan.get("steps") or [])[:5]:
        lines.append(f"{s['order']}. {s['title']}")
    if plan.get("escalation"):
        lines += ["", "⚠️ " + plan["escalation"][:200]]
    lines += ["", "Detail lengkap: nusantaraexportai.id/demo", "_(Ketik `selesai` untuk mengakhiri sesi)_"]
    text = "\n".join(lines)
    return text if len(text) <= MAX_REPLY_CHARS else text[:MAX_REPLY_CHARS - 1] + "…"


def agent_reply(transcript: str) -> str:
    from app.services.export_agent import run_agent
    final = None
    for evt in run_agent(task=transcript):
        if evt["event"] == "final":
            final = evt["data"]["plan"]
    return format_plan_for_wa(final or {"summary": "Maaf, rencana belum bisa disusun.", "steps": []}, transcript)
