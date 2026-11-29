"""
Notification Settings Routes.

GET /api/notifications/whatsapp   status opt-in pengguna
PUT /api/notifications/whatsapp   {opt_in: bool, phone?: str} — persetujuan eksplisit pengguna
"""
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.config.db_config import execute_query
from app.middleware import get_current_user
from app.services.notification_service import max_per_day

router = APIRouter()


class OptIn(BaseModel):
    opt_in: bool
    phone: Optional[str] = Field(None, max_length=20)


@router.get("/whatsapp")
def get_optin(user: dict = Depends(get_current_user)):
    rows = execute_query("SELECT wa_phone, wa_opt_in FROM users WHERE id = %s", (str(user["id"]),), fetch=True)
    r = rows[0] if rows else {}
    return {"opt_in": bool(r.get("wa_opt_in")), "phone": r.get("wa_phone"), "max_per_day": max_per_day()}


@router.put("/whatsapp")
def set_optin(req: OptIn, user: dict = Depends(get_current_user)):
    phone = re.sub(r"\D", "", req.phone or "")
    if phone.startswith("0"):
        phone = "62" + phone[1:]
    if req.opt_in and not re.fullmatch(r"62\d{8,13}", phone):
        raise HTTPException(status_code=400, detail="Nomor WhatsApp tidak valid (contoh: 0812xxxx atau 62812xxxx).")
    execute_query("UPDATE users SET wa_opt_in = %s, wa_phone = COALESCE(%s, wa_phone), "
                  "wa_opt_in_at = CASE WHEN %s THEN NOW() ELSE wa_opt_in_at END WHERE id = %s",
                  (req.opt_in, phone or None, req.opt_in, str(user["id"])))
    return get_optin(user)
