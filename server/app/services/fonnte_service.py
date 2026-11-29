"""
Fonnte WhatsApp Service — Kirim pesan WhatsApp via Fonnte API Gateway.
Docs: https://fonnte.com/docs
"""
import os
import logging
import httpx
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

FONNTE_API_URL = "https://api.fonnte.com/send"
FONNTE_TOKEN = os.getenv("FONNTE_TOKEN", "")


async def send_whatsapp_message(target: str, message: str) -> dict:
    """
    Kirim pesan WhatsApp via Fonnte API.

    Args:
        target: Nomor HP tujuan (contoh: "628123456789")
        message: Teks pesan yang akan dikirim

    Returns:
        dict respons dari Fonnte API

    Raises:
        RuntimeError: Jika FONNTE_TOKEN tidak dikonfigurasi atau request gagal
    """
    if not FONNTE_TOKEN:
        logger.error("FONNTE_TOKEN tidak dikonfigurasi di .env")
        raise RuntimeError("FONNTE_TOKEN belum dikonfigurasi. Set di file .env server.")

    # Pastikan format nomor: hilangkan karakter non-angka
    clean_target = "".join(filter(str.isdigit, target))
    if not clean_target:
        raise ValueError(f"Nomor target tidak valid: {target}")

    payload = {
        "target": clean_target,
        "message": message,
        "countryCode": "62",  # Indonesia default
    }

    headers = {
        "Authorization": FONNTE_TOKEN,
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(FONNTE_API_URL, data=payload, headers=headers)

        resp_data = resp.json()
        if resp.status_code != 200 or not resp_data.get("status"):
            reason = resp_data.get("reason", resp.text)
            logger.error(f"Fonnte API error: {reason} (HTTP {resp.status_code})")
            raise RuntimeError(f"Fonnte API gagal: {reason}")

        logger.info(f"✅ WhatsApp terkirim ke {clean_target}: {message[:50]}...")
        return resp_data

    except httpx.TimeoutException:
        logger.error("Fonnte API timeout setelah 15 detik")
        raise RuntimeError("Fonnte API timeout. Coba lagi beberapa saat.")
    except httpx.RequestError as exc:
        logger.error(f"Fonnte network error: {exc}")
        raise RuntimeError(f"Koneksi ke Fonnte gagal: {exc}")


def send_whatsapp_message_sync(target: str, message: str) -> dict:
    """Versi sinkron (untuk endpoint def/BackgroundTasks). Token dibaca saat dipanggil."""
    token = os.getenv("FONNTE_TOKEN", "")
    if not token:
        raise RuntimeError("FONNTE_TOKEN belum dikonfigurasi.")
    clean_target = "".join(filter(str.isdigit, target))
    if not clean_target:
        raise ValueError("Nomor target tidak valid")
    resp = httpx.post(FONNTE_API_URL, data={"target": clean_target, "message": message, "countryCode": "62"},
                      headers={"Authorization": token}, timeout=15.0)
    data = resp.json()
    if resp.status_code != 200 or not data.get("status"):
        raise RuntimeError(f"Fonnte API gagal: {data.get('reason', resp.text)[:120]}")
    return data
