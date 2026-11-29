"""
Vision Routes — foto produk → HS Code + audit kemasan, dan konsep kemasan ideal (AI image).

POST /api/vision/analyze                      multipart: files[] (opsional, jpg/png ≤5MB, maks 4), description, destination
POST /api/vision/packaging-concept            JSON: analysis_id? | product, destination, net_weight?, brand?, n_images
GET  /api/vision/concept-image/{filename}     gambar mockup (nama file UUID, publik)
GET  /api/vision/packaging-concept/{id}/pdf   PDF spesifikasi + checklist + mockup
"""
import base64
import logging
import os
import re
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.middleware import get_current_user
from app.rate_limit import AI_HEAVY_LIMIT, limiter
from app.services import vision_service as vs

logger = logging.getLogger(__name__)
router = APIRouter()

MAX_BYTES = 5 * 1024 * 1024
MAX_FILES = 4
ALLOWED_MIME = {"image/jpeg", "image/png"}
# Kuota generate mockup per hari (biaya model gambar)
CONCEPT_DAILY_QUOTA = {"free": 2, "starter": 5, "pro": 10, "premium": 20}


def _sniff_mime(data: bytes) -> Optional[str]:
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    return None


def _user_tier(user_id: str) -> str:
    try:
        from app.config.db_config import execute_auth_query
        row = execute_auth_query("SELECT COALESCE(subscription_tier, 'free') AS tier FROM users WHERE id = %s",
                                 (user_id,), fetch_one=True)
        if row:
            return (row.get("tier") if isinstance(row, dict) else row[0]) or "free"
    except Exception as e:
        logger.warning(f"tier lookup failed: {e}")
    return "free"


def _consume_quota(user_id: str) -> tuple:
    from app.config.redis_config import get_cache, set_cache
    tier = _user_tier(user_id)
    limit = CONCEPT_DAILY_QUOTA.get(tier, 2)
    key = f"concept_quota:{user_id}:{date.today().isoformat()}"
    used = int(get_cache(key) or 0)
    if used >= limit:
        raise HTTPException(status_code=429, detail=f"Kuota konsep kemasan harian paket {tier} ({limit}x) sudah habis.")
    set_cache(key, str(used + 1), expire=86400)
    return used + 1, limit


@router.post("/analyze")
@limiter.limit(AI_HEAVY_LIMIT)
async def analyze(request: Request,
                  files: List[UploadFile] = File(default=[]),
                  description: str = Form(default=""),
                  destination: str = Form(default="us"),
                  current_user: dict = Depends(get_current_user)):
    """Analisis foto produk/kemasan (atau deskripsi saja bila belum punya kemasan)."""
    if len(files) > MAX_FILES:
        raise HTTPException(status_code=400, detail=f"Maksimal {MAX_FILES} foto.")
    images = []
    for f in files:
        data = await f.read()
        if not data:
            continue
        if len(data) > MAX_BYTES:
            raise HTTPException(status_code=413, detail=f"Ukuran foto '{f.filename}' melebihi 5 MB.")
        mime = _sniff_mime(data)
        if mime not in ALLOWED_MIME:
            raise HTTPException(status_code=415, detail=f"Format '{f.filename}' tidak didukung. Gunakan JPG atau PNG.")
        images.append({"base64": base64.b64encode(data).decode(), "mime_type": mime})
    description = description.strip()[:500]
    if not images and len(description) < 3:
        raise HTTPException(status_code=400, detail="Unggah foto atau isi deskripsi produk.")
    return vs.analyze_product(images, description, destination[:20], str(current_user.get("id")))


class ConceptRequest(BaseModel):
    analysis_id: Optional[str] = None
    product: Optional[str] = Field(None, max_length=200)
    destination: Optional[str] = Field(None, max_length=20)
    net_weight: Optional[str] = Field(None, max_length=40)
    brand: Optional[str] = Field(None, max_length=80)
    n_images: int = Field(2, ge=1, le=3)


@router.post("/packaging-concept")
@limiter.limit(AI_HEAVY_LIMIT)
def packaging_concept(request: Request, req: ConceptRequest, current_user: dict = Depends(get_current_user)):
    """Spesifikasi kemasan ideal + checklist + 1-3 mockup gambar AI."""
    user_id = str(current_user.get("id"))
    analysis = vs.load_record(req.analysis_id) if req.analysis_id else None
    if req.analysis_id and not analysis:
        raise HTTPException(status_code=404, detail="Analisis tidak ditemukan.")
    product = req.product or (analysis or {}).get("product")
    destination = req.destination or (analysis or {}).get("destination") or "us"
    if not product:
        raise HTTPException(status_code=400, detail="Isi nama produk atau kirim analysis_id.")

    used, limit = _consume_quota(user_id)
    spec = vs.build_packaging_spec(product, destination, req.net_weight or "", req.brand or "", analysis)
    concept_id, files, prompts = vs.generate_mockups(spec, req.n_images, req.brand or "")
    dest = vs._dest(destination)
    result = {
        "concept_id": concept_id, "analysis_id": req.analysis_id, "product": product,
        "destination": dest, "destination_name": vs.COUNTRY_NAMES.get(dest, dest.upper()),
        "spec": spec.model_dump(), "checklist": vs.compliance_checklist(spec, dest, product),
        "images": [f"/api/vision/concept-image/{f}" for f in files],
        "image_prompts": prompts,
        "image_status": "ok" if files else "unavailable",
        "image_message": None if files else
            "Model gambar tidak tersedia saat ini. Spesifikasi dan checklist tetap bisa dipakai.",
        "disclaimer": vs.AI_DISCLAIMER, "quota": {"used": used, "limit": limit},
    }
    vs.save_concept(concept_id, user_id, result, product, dest)
    return result


@router.get("/concept-image/{filename}")
def concept_image(filename: str):
    if not re.fullmatch(r"[0-9a-f\-]{36}_[0-2]\.(png|jpg)", filename):
        raise HTTPException(status_code=404, detail="Gambar tidak ditemukan.")
    path = os.path.join(vs.concept_dir(), filename)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Gambar tidak ditemukan.")
    return FileResponse(path, media_type="image/png" if filename.endswith("png") else "image/jpeg")


@router.get("/packaging-concept/{concept_id}/pdf")
def concept_pdf(concept_id: str, current_user: dict = Depends(get_current_user)):
    from app.services.pdf_service import generate_packaging_concept_pdf
    concept = vs.load_record(concept_id)
    if not concept or "spec" not in concept:
        raise HTTPException(status_code=404, detail="Konsep kemasan tidak ditemukan.")
    paths = [os.path.join(vs.concept_dir(), u.rsplit("/", 1)[-1]) for u in concept.get("images", [])]
    fp = generate_packaging_concept_pdf(concept, [p for p in paths if os.path.exists(p)])
    return FileResponse(fp, media_type="application/pdf", filename=os.path.basename(fp))
