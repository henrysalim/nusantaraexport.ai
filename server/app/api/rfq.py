"""
RFQ Routes — buyer mengirim permintaan penawaran, UMKM membalas (dibantu draf AI).

POST  /api/rfq                         (buyer)  buat RFQ
GET   /api/rfq/mine                    (buyer)  RFQ milik buyer
GET   /api/rfq/inbox                   (umkm)   RFQ untuk produk milik UMKM
GET   /api/rfq/{id}                    (pihak terkait) detail + pesan
POST  /api/rfq/{id}/messages           (pihak terkait) kirim pesan
POST  /api/rfq/{id}/ai-draft           (umkm pemilik produk) 3 varian draf, disimpan sebagai draf (tidak terkirim)
POST  /api/rfq/{id}/messages/{mid}/send (umkm) kirim draf setelah disetujui/disunting
PATCH /api/rfq/{id}/status             (pihak terkait) ubah status
"""
import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.middleware import get_current_user, require_role
from app.rate_limit import AI_HEAVY_LIMIT, limiter
from app.services import rfq_service as svc

logger = logging.getLogger(__name__)
router = APIRouter()

VALID_STATUS = {"open", "replied", "negotiating", "accepted", "declined", "closed"}


class RFQCreate(BaseModel):
    product_id: str
    quantity: float = Field(..., gt=0, le=10_000_000)
    quantity_unit: str = Field("kg", max_length=20)
    target_price_usd: Optional[float] = Field(None, gt=0)
    destination_country: Optional[str] = Field(None, max_length=60)
    incoterm: Optional[str] = Field("FOB", max_length=10)
    message: Optional[str] = Field(None, max_length=2000)


class MessageCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)


class SendDraft(BaseModel):
    body: Optional[str] = Field(None, max_length=4000)


class StatusUpdate(BaseModel):
    status: str


def _load(rfq_id: str, user: dict) -> dict:
    try:
        rfq = svc.get_rfq(rfq_id)
    except Exception:
        rfq = None
    # 404 juga untuk RFQ milik orang lain → tidak membocorkan keberadaan data
    if not rfq or not svc.can_access(rfq, user):
        raise HTTPException(status_code=404, detail="RFQ tidak ditemukan.")
    return rfq


@router.post("", status_code=201)
def create_rfq(req: RFQCreate, background_tasks: BackgroundTasks, user: dict = Depends(require_role("buyer"))):
    product = svc.get_product(req.product_id)
    if not product or product.get("status") != "active":
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan.")
    rfq = svc.create_rfq(str(user["id"]), req.model_dump())
    from app.services.notification_service import notify_new_rfq
    background_tasks.add_task(notify_new_rfq, rfq)  # WhatsApp ke UMKM (hanya bila opt-in)
    return rfq


@router.get("/mine")
def my_rfqs(user: dict = Depends(require_role("buyer"))):
    return svc.list_for_buyer(str(user["id"]))


@router.get("/inbox")
def inbox(user: dict = Depends(require_role("umkm", "admin"))):
    return svc.list_for_seller(str(user["id"]))


@router.get("/{rfq_id}")
def rfq_detail(rfq_id: str, user: dict = Depends(get_current_user)):
    rfq = _load(rfq_id, user)
    return {**rfq, "messages": svc.list_messages(rfq_id, str(user["id"]))}


@router.post("/{rfq_id}/messages", status_code=201)
def post_message(rfq_id: str, req: MessageCreate, user: dict = Depends(get_current_user)):
    rfq = _load(rfq_id, user)
    msg = svc.add_message(rfq_id, str(user["id"]), req.body.strip())
    if str(user["id"]) == rfq.get("seller_id") and rfq["status"] == "open":
        svc.set_status(rfq_id, "replied")
    return msg


@router.post("/{rfq_id}/ai-draft")
@limiter.limit(AI_HEAVY_LIMIT)
def ai_draft(request: Request, rfq_id: str, user: dict = Depends(require_role("umkm", "admin"))):
    rfq = _load(rfq_id, user)
    if str(user["id"]) != rfq.get("seller_id"):
        raise HTTPException(status_code=404, detail="RFQ tidak ditemukan.")
    result = svc.generate_ai_draft(rfq)
    drafts = []
    for v in result["variants"]:
        m = svc.add_message(rfq_id, str(user["id"]), v["body"], is_ai_draft=True, sent=False)
        drafts.append({**v, "message_id": m["id"]})
    return {"drafts": drafts, "facts": result["facts"], "source": result["source"],
            "note": "Draf AI belum terkirim. Periksa, sunting bila perlu, lalu kirim."}


@router.post("/{rfq_id}/messages/{message_id}/send")
def send_draft(rfq_id: str, message_id: str, req: SendDraft, user: dict = Depends(require_role("umkm", "admin"))):
    _load(rfq_id, user)
    msg = svc.send_draft(rfq_id, message_id, str(user["id"]), req.body)
    if not msg:
        raise HTTPException(status_code=404, detail="Draf tidak ditemukan atau sudah terkirim.")
    return msg


@router.patch("/{rfq_id}/status")
def update_status(rfq_id: str, req: StatusUpdate, user: dict = Depends(get_current_user)):
    _load(rfq_id, user)
    if req.status not in VALID_STATUS:
        raise HTTPException(status_code=400, detail="Status tidak valid.")
    svc.set_status(rfq_id, req.status)
    return {"id": rfq_id, "status": req.status}
