"""
Badge & Catalog Routes.

POST /api/badges/issue            (umkm pemilik produk) terbitkan badge bila syarat terpenuhi
GET  /api/badges/verify/{id}      PUBLIK — valid | dimodifikasi | dicabut | kedaluwarsa | tidak_ditemukan
GET  /api/badges/{id}/qr.png      PUBLIK — QR ke halaman /verifikasi/:id
POST /api/badges/{id}/revoke      (umkm pemilik) cabut badge
GET  /api/catalog                 PUBLIK — katalog produk (Inggris) + status badge, filter q/category/hs_code/verified
GET  /api/catalog/{id}            PUBLIK — detail produk + badge
"""
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.config.db_config import execute_query
from app.middleware import require_role
from app.services import badge_service as bs

logger = logging.getLogger(__name__)
router = APIRouter()
catalog_router = APIRouter()


class IssueRequest(BaseModel):
    product_id: str
    destination: str = Field("de", max_length=20)
    owned_documents: List[str] = Field(default_factory=list, max_length=30)
    analysis_id: Optional[str] = None


class RevokeRequest(BaseModel):
    reason: str = Field("Dicabut oleh penjual", max_length=300)


def _product(product_id: str) -> Optional[dict]:
    try:
        rows = execute_query("SELECT id, user_id, name, hs_code, status FROM marketplace_products WHERE id = %s",
                             (product_id,), fetch=True)
    except Exception:
        rows = []
    return dict(rows[0]) if rows else None


@router.post("/issue")
def issue(req: IssueRequest, user: dict = Depends(require_role("umkm", "admin"))):
    product = _product(req.product_id)
    if not product or str(product.get("user_id")) != str(user["id"]):
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan.")
    return bs.issue_badge(str(user["id"]), product, req.destination, req.owned_documents, req.analysis_id)


@router.get("/verify/{badge_id}")
def verify(badge_id: str):
    return bs.verify_badge(badge_id)


@router.get("/{badge_id}/qr.png")
def qr(badge_id: str):
    if bs.verify_badge(badge_id)["status"] == "tidak_ditemukan":
        raise HTTPException(status_code=404, detail="Badge tidak ditemukan.")
    return Response(bs.qr_png(badge_id), media_type="image/png")


@router.post("/{badge_id}/revoke")
def revoke(badge_id: str, req: RevokeRequest, user: dict = Depends(require_role("umkm", "admin"))):
    if not bs.revoke_badge(badge_id, str(user["id"]), req.reason):
        raise HTTPException(status_code=404, detail="Badge tidak ditemukan.")
    return {"badge_id": badge_id, "revoked": True}


# ── Katalog publik (Inggris) ─────────────────────────────────────────────────
_CATALOG_COLS = """id, user_id, name, hs_code, category, description, price_usd, min_order_qty,
    location, lead_time, packaging, seller_name, images, created_at"""


def _row(r: dict, badges: dict) -> dict:
    d = dict(r)
    d["id"] = str(d["id"]); d["user_id"] = str(d["user_id"]) if d.get("user_id") else None
    d["price_usd"] = float(d["price_usd"]) if d.get("price_usd") is not None else None
    d["created_at"] = str(d.get("created_at"))
    d["badge_id"] = badges.get(d["id"])
    d["verified"] = bool(d["badge_id"])
    return d


@catalog_router.get("")
def catalog(q: Optional[str] = None, category: Optional[str] = None, hs_code: Optional[str] = None,
            verified: bool = False, limit: int = 50):
    sql, params = f"SELECT {_CATALOG_COLS} FROM marketplace_products WHERE status = 'active'", []
    if q:
        sql += " AND (name ILIKE %s OR description ILIKE %s)"; params += [f"%{q}%", f"%{q}%"]
    if category:
        sql += " AND category ILIKE %s"; params.append(category)
    if hs_code:
        sql += " AND REPLACE(hs_code, '.', '') LIKE %s"; params.append(hs_code.replace(".", "") + "%")
    sql += " ORDER BY created_at DESC LIMIT %s"; params.append(max(1, min(limit, 100)))
    rows = execute_query(sql, tuple(params), fetch=True) or []
    badges = bs.active_badges_for_products([str(r["id"]) for r in rows])
    items = [_row(r, badges) for r in rows]
    return [i for i in items if i["verified"]] if verified else items


@catalog_router.get("/{product_id}")
def catalog_detail(product_id: str):
    try:
        rows = execute_query(f"SELECT {_CATALOG_COLS} FROM marketplace_products WHERE id = %s AND status = 'active'",
                             (product_id,), fetch=True)
    except Exception:
        rows = []
    if not rows:
        raise HTTPException(status_code=404, detail="Product not found.")
    return _row(rows[0], bs.active_badges_for_products([product_id]))
