"""
Matchmaking Routes.

GET /api/match/products-for-buyer            (buyer)  produk yang cocok dengan profil minat buyer
GET /api/match/buyers-for-product?product_id (umkm pemilik produk) buyer yang cocok
Setiap hasil punya score (0-100), components, weights, dan reasons[].
"""
from fastapi import APIRouter, Depends, HTTPException, Query

from app.config.db_config import execute_query
from app.middleware import require_role
from app.services import matchmaking_service as ms

router = APIRouter()


@router.get("/products-for-buyer")
def products_for_buyer(top_n: int = Query(5, ge=1, le=20), user: dict = Depends(require_role("buyer", "admin"))):
    return ms.products_for_buyer(str(user["id"]), top_n)


@router.get("/buyers-for-product")
def buyers_for_product(product_id: str, top_n: int = Query(5, ge=1, le=20),
                       user: dict = Depends(require_role("umkm", "admin"))):
    try:
        rows = execute_query("SELECT user_id FROM marketplace_products WHERE id = %s", (product_id,), fetch=True)
    except Exception:
        rows = []
    if not rows or (str(rows[0]["user_id"]) != str(user["id"]) and user.get("role") != "admin"):
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan.")
    return ms.buyers_for_product(product_id, top_n)


@router.get("/my-products")
def my_products(user: dict = Depends(require_role("umkm", "admin"))):
    """Produk milik UMKM (untuk memilih produk di dasbor)."""
    rows = execute_query("SELECT id, name, hs_code, category, price_usd FROM marketplace_products "
                         "WHERE user_id = %s ORDER BY created_at DESC", (str(user["id"]),), fetch=True) or []
    return [{**dict(r), "id": str(r["id"]), "price_usd": float(r["price_usd"])} for r in rows]
