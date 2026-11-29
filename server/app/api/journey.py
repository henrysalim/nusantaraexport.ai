"""
Export Journey Routes.

POST  /api/journey                       buat perjalanan {product_name, destination, product_id?}
GET   /api/journey/mine                  semua perjalanan pengguna (dengan status & langkah berikutnya)
GET   /api/journey/next-action           langkah berikutnya untuk perjalanan aktif (untuk banner di tiap fitur)
GET   /api/journey/{id}                  detail
PATCH /api/journey/{id}                  ubah product_id / status
PATCH /api/journey/{id}/steps/{step_key} konfirmasi manual (mis. pengiriman)
POST  /api/journey/reminders/run         kirim pengingat WA (cron; header X-Cron-Secret = CRON_SECRET)
"""
import os
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from app.middleware import get_current_user
from app.services import journey_service as js

router = APIRouter()
MANUAL_STEPS = {"pengiriman", "pasca_ekspor", "cari_pembeli", "negosiasi", "dokumen"}


class JourneyCreate(BaseModel):
    product_name: str = Field(..., min_length=2, max_length=200)
    destination: str = Field(..., min_length=2, max_length=10)
    product_id: Optional[str] = None


class JourneyUpdate(BaseModel):
    product_id: Optional[str] = None
    status: Optional[str] = None


class StepUpdate(BaseModel):
    status: str = "selesai"
    note: Optional[str] = Field(None, max_length=500)


def _own_product(product_id: Optional[str], user_id: str) -> Optional[str]:
    if not product_id:
        return None
    from app.config.db_config import execute_query
    rows = execute_query("SELECT 1 FROM marketplace_products WHERE id = %s AND user_id = %s", (product_id, user_id), fetch=True)
    if not rows:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan.")
    return product_id


@router.post("", status_code=201)
def create(req: JourneyCreate, user: dict = Depends(get_current_user)):
    uid = str(user["id"])
    return js.create_journey(uid, req.product_name, req.destination, _own_product(req.product_id, uid))


@router.get("/mine")
def mine(user: dict = Depends(get_current_user)):
    return js.list_journeys(str(user["id"]))


@router.get("/next-action")
def next_action(product_name: Optional[str] = None, user: dict = Depends(get_current_user)):
    return js.next_action_for_user(str(user["id"]), product_name)


@router.post("/reminders/run")
def run_reminders(x_cron_secret: Optional[str] = Header(None)):
    secret = os.getenv("CRON_SECRET", "")
    if not secret or x_cron_secret != secret:
        raise HTTPException(status_code=403, detail="Forbidden")
    return js.send_reminders()


@router.get("/{journey_id}")
def detail(journey_id: str, user: dict = Depends(get_current_user)):
    try:
        j = js.get_journey(journey_id, str(user["id"]))
    except Exception:
        j = None
    if not j:
        raise HTTPException(status_code=404, detail="Perjalanan tidak ditemukan.")
    return j


@router.patch("/{journey_id}")
def update(journey_id: str, req: JourneyUpdate, user: dict = Depends(get_current_user)):
    from app.config.db_config import execute_query
    uid = str(user["id"])
    detail(journey_id, user)
    if req.product_id is not None:
        execute_query("UPDATE export_journeys SET product_id = %s, last_activity_at = NOW() WHERE id = %s",
                      (_own_product(req.product_id, uid), journey_id))
    if req.status in ("active", "done", "archived"):
        execute_query("UPDATE export_journeys SET status = %s WHERE id = %s", (req.status, journey_id))
    return js.get_journey(journey_id, uid)


@router.patch("/{journey_id}/steps/{step_key}")
def update_step(journey_id: str, step_key: str, req: StepUpdate, user: dict = Depends(get_current_user)):
    detail(journey_id, user)
    if step_key not in MANUAL_STEPS:
        raise HTTPException(status_code=400, detail="Langkah ini dihitung otomatis dari hasil fitur.")
    if req.status not in ("selesai", "berjalan", "belum"):
        raise HTTPException(status_code=400, detail="Status tidak valid.")
    js.record_step_for_journey(journey_id, step_key, req.status, result={"note": req.note, "manual": True} if req.note else {"manual": True})
    return js.get_journey(journey_id, str(user["id"]))
