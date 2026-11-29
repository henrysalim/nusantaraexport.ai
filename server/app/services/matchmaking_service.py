"""
Matchmaking Service — mencocokkan buyer ↔ produk dengan skor gabungan yang bisa dijelaskan.

skor = w_embedding × kemiripan semantik (cosine embedding minat buyer vs produk)
     + w_hs        × kecocokan HS Code 4 digit
     + w_country   × negara buyer termasuk negara tujuan teratas produk (data pasar)
     + w_trend     × tren pasar positif (pertumbuhan dari data pasar)

Bobot di MATCH_WEIGHTS (bisa diubah lewat env MATCH_WEIGHTS='{"embedding":0.4,...}').
Setiap faktor menghasilkan alasan[] yang hanya memakai data yang benar-benar ada;
bila data tidak tersedia, alasan menyebutkan itu. Tanpa embedding → pakai kemiripan kata (Jaccard).
"""
import json
import logging
import math
import os
import re
from typing import List, Optional

import requests

from app.config.db_config import execute_query

logger = logging.getLogger(__name__)

EMBED_DIM = 768
DEFAULT_WEIGHTS = {"embedding": 0.40, "hs": 0.30, "country": 0.20, "trend": 0.10}


def weights() -> dict:
    try:
        return {**DEFAULT_WEIGHTS, **json.loads(os.getenv("MATCH_WEIGHTS", "{}"))}
    except Exception:
        return DEFAULT_WEIGHTS


# ── Embedding (Gemini → OpenAI → None) ───────────────────────────────────────
def embed(text: str) -> tuple:
    """Return (vector[768] | None, model_name | None)."""
    gkey = os.getenv("GEMINI_API_KEY", "").strip().strip('"')
    if gkey:
        try:
            r = requests.post(
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent",
                headers={"x-goog-api-key": gkey},
                json={"content": {"parts": [{"text": text}]}, "outputDimensionality": EMBED_DIM}, timeout=20)
            r.raise_for_status()
            return r.json()["embedding"]["values"], "gemini-embedding-001"
        except Exception as e:
            logger.warning(f"Gemini embedding gagal: {type(e).__name__}")
    okey = os.getenv("OPENAI_API_KEY", "").strip().strip('"')
    if okey:
        try:
            r = requests.post("https://api.openai.com/v1/embeddings", headers={"Authorization": f"Bearer {okey}"},
                              json={"model": "text-embedding-3-small", "input": text, "dimensions": EMBED_DIM},
                              timeout=20)
            r.raise_for_status()
            return r.json()["data"][0]["embedding"], "text-embedding-3-small"
        except Exception as e:
            logger.warning(f"OpenAI embedding gagal: {type(e).__name__}")
    return None, None


def product_text(p: dict) -> str:
    return f"{p.get('name', '')}. {p.get('category', '')}. HS {p.get('hs_code', '')}. {p.get('description', '')}"


def buyer_text(b: dict) -> str:
    cats = ", ".join(_jl(b.get("target_categories")))
    hs = ", ".join(_jl(b.get("interested_hs_codes")))
    return f"{b.get('company_name', '')} ({b.get('country', '')}). Interested in: {cats}. HS {hs}. {b.get('notes', '')}"


def _jl(v) -> list:
    if isinstance(v, list):
        return v
    try:
        return json.loads(v or "[]")
    except Exception:
        return []


def _vec(v) -> Optional[List[float]]:
    if v is None:
        return None
    if isinstance(v, str):
        return [float(x) for x in v.strip("[]").split(",") if x]
    return list(v)


def _cos(a, b) -> float:
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


def _jaccard(a: str, b: str) -> float:
    wa = {w for w in re.findall(r"[a-z]{3,}", a.lower())}
    wb = {w for w in re.findall(r"[a-z]{3,}", b.lower())}
    return len(wa & wb) / len(wa | wb) if wa | wb else 0.0


def _hs4(code) -> str:
    return re.sub(r"\D", "", str(code or ""))[:4]


# ── Data pasar (fallback JSON agar deterministik & cepat) ────────────────────
_M49_TO_ISO2 = {"276": "de", "392": "jp", "842": "us", "156": "cn", "410": "kr", "036": "au", "36": "au",
                "702": "sg", "528": "nl", "826": "gb", "380": "it", "250": "fr", "458": "my"}


def market_context(hs4: str) -> dict:
    from app.services.comtrade_service import fetch_fallback_analysis
    if not hs4:
        return {}
    data = fetch_fallback_analysis(hs4) or {}
    if str(data.get("hs_code", ""))[:4] != hs4:
        return {}  # fallback memberi komoditas default (bukan HS ini) → anggap tidak ada data
    tops = data.get("top_destinations") or []
    return {"top": {_M49_TO_ISO2.get(str(d.get("country_code")), ""): d for d in tops},
            "growth": data.get("growth"), "source": data.get("data_source") or "market_fallback.json"}


def _growth_pct(g) -> Optional[float]:
    try:
        return float(str(g).replace("%", "").replace("+", ""))
    except Exception:
        return None


# ── Skor ─────────────────────────────────────────────────────────────────────
def score_pair(product: dict, buyer: dict, w: Optional[dict] = None) -> dict:
    w = w or weights()
    reasons, comp = [], {}
    pv, bv = _vec(product.get("embedding")), _vec(buyer.get("embedding"))
    if pv and bv:
        sim = max(0.0, _cos(pv, bv)); comp["embedding"] = sim
        reasons.append(f"Kemiripan minat buyer dengan produk {sim:.0%} (embedding semantik)")
    else:
        sim = _jaccard(product_text(product), buyer_text(buyer)); comp["embedding"] = sim
        reasons.append(f"Kemiripan kata kunci {sim:.0%} (embedding belum tersedia)")

    p_hs = _hs4(product.get("hs_code"))
    b_hs = {_hs4(h) for h in _jl(buyer.get("interested_hs_codes"))}
    comp["hs"] = 1.0 if p_hs and p_hs in b_hs else 0.0
    reasons.append(f"HS {p_hs} cocok dengan minat buyer" if comp["hs"] else
                   f"HS {p_hs or '-'} tidak ada di daftar minat buyer")

    mk = market_context(p_hs)
    cc = (buyer.get("country_code") or "").lower()
    if mk:
        top = mk["top"].get(cc)
        comp["country"] = 1.0 if top else 0.0
        reasons.append(
            f"{buyer.get('country')} termasuk negara tujuan teratas untuk HS {p_hs} "
            f"(permintaan ±USD {top['demand_usd'] / 1e6:,.0f} juta, {mk['source']})" if top else
            f"{buyer.get('country')} bukan negara tujuan teratas untuk HS {p_hs} ({mk['source']})")
        g = _growth_pct(mk.get("growth"))
        comp["trend"] = 1.0 if g is not None and g > 0 else 0.0
        reasons.append(f"Tren pasar HS {p_hs}: {mk['growth']} ({mk['source']})" if g is not None
                       else "Data tren pasar tidak tersedia")
    else:
        comp["country"] = comp["trend"] = 0.0
        reasons.append(f"Data pasar untuk HS {p_hs or '-'} tidak tersedia; faktor negara & tren tidak dihitung")

    score = sum(w[k] * comp[k] for k in w)
    return {"score": round(score * 100, 1), "components": {k: round(v, 3) for k, v in comp.items()},
            "weights": w, "reasons": reasons}


_P_COLS = "id, user_id, name, hs_code, category, description, price_usd, seller_name, embedding::text AS embedding"
_B_COLS = ("id, user_id, company_name, country, country_code, target_categories, interested_hs_codes, "
           "notes, is_verified, embedding::text AS embedding")


def products_for_buyer(buyer_user_id: str, top_n: int = 5) -> dict:
    rows = execute_query(f"SELECT {_B_COLS} FROM marketplace_buyers WHERE user_id = %s LIMIT 1",
                         (buyer_user_id,), fetch=True)
    if not rows:
        return {"buyer": None, "matches": [], "note": "Profil minat buyer belum diisi."}
    buyer = dict(rows[0])
    products = execute_query(f"SELECT {_P_COLS} FROM marketplace_products WHERE status = 'active'", fetch=True) or []
    ranked = sorted(({"product": _pub(p, "product"), **score_pair(dict(p), buyer)} for p in products),
                    key=lambda m: (-m["score"], m["product"]["name"]))
    return {"buyer": _pub(buyer, "buyer"), "matches": ranked[:top_n]}


def buyers_for_product(product_id: str, top_n: int = 5) -> dict:
    rows = execute_query(f"SELECT {_P_COLS} FROM marketplace_products WHERE id = %s", (product_id,), fetch=True)
    if not rows:
        return {"product": None, "matches": []}
    product = dict(rows[0])
    buyers = execute_query(f"SELECT {_B_COLS} FROM marketplace_buyers", fetch=True) or []
    ranked = sorted(({"buyer": _pub(b, "buyer"), **score_pair(product, dict(b))} for b in buyers),
                    key=lambda m: (-m["score"], m["buyer"]["company_name"]))
    return {"product": _pub(product, "product"), "matches": ranked[:top_n]}


def _pub(row: dict, kind: str) -> dict:
    d = {k: v for k, v in dict(row).items() if k != "embedding"}
    for k in ("id", "user_id"):
        if d.get(k) is not None:
            d[k] = str(d[k])
    if kind == "product" and d.get("price_usd") is not None:
        d["price_usd"] = float(d["price_usd"])
    if kind == "buyer":
        d.pop("contact_email", None)
        d["target_categories"] = _jl(d.get("target_categories"))
        d["interested_hs_codes"] = _jl(d.get("interested_hs_codes"))
    return d


def backfill(force: bool = False) -> dict:
    """Isi kolom embedding produk & buyer yang masih kosong."""
    done = {"products": 0, "buyers": 0, "failed": 0}
    cond = "" if force else " WHERE embedding IS NULL"
    for table, text_fn, key in (("marketplace_products", product_text, "products"),
                                ("marketplace_buyers", buyer_text, "buyers")):
        for r in execute_query(f"SELECT * FROM {table}{cond}", fetch=True) or []:
            vec, model = embed(text_fn(dict(r)))
            if not vec:
                done["failed"] += 1
                continue
            execute_query(f"UPDATE {table} SET embedding = %s::vector, embedding_model = %s WHERE id = %s",
                          ("[" + ",".join(f"{x:.6f}" for x in vec) + "]", model, r["id"]))
            done[key] += 1
    return done
