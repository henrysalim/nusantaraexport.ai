"""
Rate limiter bersama (slowapi, per IP).

Dipisah dari main.py agar router bisa memakai `@limiter.limit(...)` tanpa
circular import. Endpoint yang memanggil LLM (biaya per request) wajib dibatasi.
"""
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

# Batas default untuk endpoint yang memanggil Gemini berkali-kali (agen, vision).
AI_HEAVY_LIMIT = "10/minute"
