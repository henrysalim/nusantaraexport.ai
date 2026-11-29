"""
Market Gap Scorer v2 — peluang ekspor per negara tujuan (rumus tertimbang transparan, BUKAN model ML).

Data per negara X untuk HS 6 digit (UN Comtrade, flow M, reporter = X):
  - impor X dari dunia (partner 0) dan dari Indonesia (partner 360), 5 tahun terakhir yang tersedia
  - tahun dinamis: diminta [tahun_ini-5 .. tahun_ini-1], dipakai 3 tahun terbaru yang ada datanya
  - harga impor rata-rata = nilai / berat bersih (USD/kg) tahun terbaru
Cache: tabel comtrade_cache (TTL COMTRADE_CACHE_DAYS, default 7 hari). Gagal → market_fallback.json (ditandai).

Komponen skor (masing-masing 0..1, bobot di MARKET_WEIGHTS):
  market_size  : log10(impor USD) dinormalisasi 1 juta .. 5 miliar
  trend        : CAGR 3 tahun, -20% → 0 .. +20% → 1
  share_gap    : 1 - pangsa Indonesia di impor negara X
  regulatory   : 1 - (jumlah elemen kemasan wajib / 15)  (packaging_regulations.json)
  margin       : estimasi margin / 40%  (hanya bila HPP diisi; bila tidak, bobot dibagi ulang)
Setiap angka membawa sumber + tahun.
"""
import json
import logging
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Optional

import requests

from app.config.db_config import execute_query

logger = logging.getLogger(__name__)

COMTRADE_URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS"
IDN = "360"
DEFAULT_WEIGHTS = {"market_size": 0.25, "trend": 0.20, "share_gap": 0.20, "regulatory": 0.15, "margin": 0.20}
# Kandidat negara tujuan: kode app (ISO-2) → (M49, nama)
CANDIDATES = {
    "us": ("842", "Amerika Serikat"), "de": ("276", "Jerman"), "jp": ("392", "Jepang"), "cn": ("156", "Tiongkok"),
    "nl": ("528", "Belanda"), "kr": ("410", "Korea Selatan"), "au": ("36", "Australia"), "gb": ("826", "Inggris"),
    "sg": ("702", "Singapura"), "it": ("380", "Italia"), "fr": ("251", "Prancis"), "my": ("458", "Malaysia"),
}
FALLBACK_M49 = {"842": "us", "276": "de", "392": "jp", "156": "cn", "528": "nl", "410": "kr", "036": "au", "36": "au",
                "826": "gb", "702": "sg", "380": "it", "250": "fr", "251": "fr", "458": "my"}


def weights() -> dict:
    try:
        return {**DEFAULT_WEIGHTS, **json.loads(os.getenv("MARKET_WEIGHTS", "{}"))}
    except Exception:
        return DEFAULT_WEIGHTS


def _usd_idr() -> float:
    return float(os.getenv("USD_IDR_RATE", "16000"))


# ── Comtrade + cache ─────────────────────────────────────────────────────────
def _cache_get(key: str) -> Optional[dict]:
    days = int(os.getenv("COMTRADE_CACHE_DAYS", "7"))
    rows = execute_query("SELECT payload, fetched_at FROM comtrade_cache WHERE cache_key = %s "
                         "AND fetched_at > NOW() - make_interval(days => %s)", (key, days), fetch=True)
    if rows:
        p = rows[0]["payload"]
        return {**(p if isinstance(p, dict) else json.loads(p)), "fetched_at": str(rows[0]["fetched_at"])}
    return None


def _cache_put(key: str, payload: dict):
    execute_query("INSERT INTO comtrade_cache (cache_key, payload, fetched_at) VALUES (%s,%s,NOW()) "
                  "ON CONFLICT (cache_key) DO UPDATE SET payload = EXCLUDED.payload, fetched_at = NOW()",
                  (key, json.dumps(payload)))


def fetch_imports(reporter_m49: str, hs6: str) -> Optional[dict]:
    """{years: {year: {"world": usd, "idn": usd, "world_kg": kg}}} atau None bila gagal."""
    y = datetime.now(timezone.utc).year
    periods = ",".join(str(p) for p in range(y - 5, y))
    key = f"M:{reporter_m49}:{hs6}:{periods}"
    cached = _cache_get(key)
    if cached:
        return {**cached, "cached": True}
    api_key = os.getenv("COMTRADE_API_KEY", "")
    if not api_key:
        return None
    try:
        r = requests.get(COMTRADE_URL, headers={"Ocp-Apim-Subscription-Key": api_key}, timeout=20, params={
            "reporterCode": reporter_m49, "period": periods, "cmdCode": hs6, "flowCode": "M",
            "partnerCode": f"0,{IDN}", "partner2Code": "0", "customsCode": "C00", "motCode": "0"})
        r.raise_for_status()
        years: dict = {}
        for d in r.json().get("data", []):
            yr = str(d["period"])
            slot = years.setdefault(yr, {"world": None, "idn": 0.0, "world_kg": None})
            if str(d["partnerCode"]) == "0":
                slot["world"] = float(d.get("primaryValue") or 0)
                slot["world_kg"] = float(d.get("netWgt") or 0) or None
            elif str(d["partnerCode"]) == IDN:
                slot["idn"] = float(d.get("primaryValue") or 0)
        years = {k: v for k, v in years.items() if v["world"]}
        if not years:
            return None
        payload = {"years": years}
        _cache_put(key, payload)
        return {**payload, "cached": False, "fetched_at": datetime.now(timezone.utc).isoformat()}
    except Exception as e:
        logger.warning(f"Comtrade M {reporter_m49}/{hs6} gagal: {type(e).__name__}")
        return None


def _fallback_for(country: str, hs6: str) -> Optional[dict]:
    from app.services.comtrade_service import fetch_fallback_analysis
    data = fetch_fallback_analysis(hs6[:4]) or {}
    if str(data.get("hs_code", ""))[:4] != hs6[:4]:
        return None
    for d in data.get("top_destinations") or []:
        if FALLBACK_M49.get(str(d.get("country_code"))) == country:
            return {"import_usd": float(d.get("demand_usd") or 0), "growth": data.get("growth"),
                    "source": data.get("data_source") or "market_fallback.json"}
    return None


# ── Komponen & skor ──────────────────────────────────────────────────────────
def _clip(x: float) -> float:
    return max(0.0, min(1.0, x))


def size_component(usd: float) -> float:
    return _clip((math.log10(max(usd, 1)) - 6) / (math.log10(5e9) - 6)) if usd else 0.0


def trend_component(cagr: Optional[float]) -> Optional[float]:
    return None if cagr is None else _clip((cagr + 0.20) / 0.40)


def regulatory_component(required_items: int) -> float:
    return _clip(1 - required_items / 15)


def margin_component(margin: Optional[float]) -> Optional[float]:
    return None if margin is None else _clip(margin / 0.40)


def weighted_score(components: dict, w: dict) -> tuple:
    """Komponen None dikeluarkan dan bobot sisanya dinormalisasi ulang. Return (skor 0-100, bobot dipakai)."""
    used = {k: w[k] for k, v in components.items() if v is not None and k in w}
    total = sum(used.values()) or 1
    score = sum(components[k] * used[k] / total for k in used)
    return round(score * 100, 1), {k: round(v / total, 3) for k, v in used.items()}


def estimate_margin(price_usd_kg: Optional[float], hpp_idr_kg: Optional[float], country_name: str,
                    commodity: str, tariff_pct: float = 0.0) -> Optional[dict]:
    """Margin per kg FOB→CIF sederhana. None bila harga pasar atau HPP tidak ada (tidak menebak)."""
    if not price_usd_kg or not hpp_idr_kg:
        return None
    from app.services.readiness_service import _get_freight_rate
    freight_idr, freight_note = _get_freight_rate(country_name)
    fx = _usd_idr()
    revenue = price_usd_kg * fx
    tariff = revenue * tariff_pct / 100
    cost = hpp_idr_kg + freight_idr + tariff
    profit = revenue - cost
    return {"price_usd_kg": round(price_usd_kg, 2), "revenue_idr_kg": round(revenue), "hpp_idr_kg": round(hpp_idr_kg),
            "freight_idr_kg": freight_idr, "tariff_idr_kg": round(tariff), "profit_idr_kg": round(profit),
            "margin": round(profit / revenue, 3) if revenue else None, "roi": round(profit / cost, 3) if cost else None,
            "assumptions": [f"Kurs USD/IDR {fx:,.0f} (env USD_IDR_RATE)", f"Freight: {freight_note}",
                            f"Bea masuk {tariff_pct}% (isi sesuai tarif negara tujuan)",
                            "Harga jual = harga impor rata-rata Comtrade (CIF), belum dikurangi margin importir"]}


def analyze_country(country: str, hs6: str, commodity: str, hpp_idr_kg: Optional[float] = None,
                    market_price_usd_kg: Optional[float] = None, tariff_pct: float = 0.0, w: Optional[dict] = None) -> dict:
    from app.services.packaging_service import build_checklist
    w = w or weights()
    m49, name = CANDIDATES.get(country, (None, country.upper()))
    data = fetch_imports(m49, hs6) if m49 else None
    facts, notes = {}, []
    if data:
        yrs = sorted(data["years"])[-3:]
        latest = data["years"][yrs[-1]]
        first = data["years"][yrs[0]]
        src = f"UN Comtrade (impor {name}, HS {hs6})" + (" — cache" if data.get("cached") else " — live")
        n = int(yrs[-1]) - int(yrs[0])
        cagr = ((latest["world"] / first["world"]) ** (1 / n) - 1) if n > 0 and first["world"] else None
        share = latest["idn"] / latest["world"] if latest["world"] else 0.0
        unit_price = latest["world"] / latest["world_kg"] if latest.get("world_kg") else None
        facts = {
            "import_usd": {"value": round(latest["world"]), "year": yrs[-1], "source": src},
            "import_from_idn_usd": {"value": round(latest["idn"]), "year": yrs[-1], "source": src},
            "idn_share": {"value": round(share, 4), "year": yrs[-1], "source": src},
            "cagr": {"value": round(cagr, 4) if cagr is not None else None, "years": f"{yrs[0]}–{yrs[-1]}", "source": src},
            "avg_import_price_usd_kg": {"value": round(unit_price, 2) if unit_price else None, "year": yrs[-1],
                                        "source": src + " (nilai/berat bersih)"},
            "series": {y: {"world": round(data["years"][y]["world"]), "idn": round(data["years"][y]["idn"])} for y in yrs},
        }
        live = True
    else:
        fb = _fallback_for(country, hs6)
        live = False
        if fb:
            g = None
            try:
                g = float(str(fb["growth"]).replace("%", "").replace("+", "")) / 100
            except Exception:
                pass
            facts = {"import_usd": {"value": round(fb["import_usd"]), "year": None, "source": fb["source"] + " (cadangan)"},
                     "idn_share": {"value": None, "source": "tidak tersedia di data cadangan"},
                     "cagr": {"value": g, "years": None, "source": fb["source"] + " (cadangan, pertumbuhan global)"}}
            notes.append("Data cadangan (market_fallback.json), bukan data live Comtrade.")
        else:
            notes.append(f"Tidak ada data impor {name} untuk HS {hs6}.")

    required = sum(1 for i in build_checklist(country, commodity) if i.get("required"))
    price = market_price_usd_kg or (facts.get("avg_import_price_usd_kg") or {}).get("value")
    if market_price_usd_kg:
        notes.append("Harga pasar dari input pengguna.")
    margin = estimate_margin(price, hpp_idr_kg, name, commodity, tariff_pct)
    if not hpp_idr_kg:
        notes.append("Isi HPP per kg untuk menghitung margin & ROI.")
    elif not price:
        notes.append("Harga pasar tidak tersedia; isi harga pasar untuk menghitung margin.")

    share_v = (facts.get("idn_share") or {}).get("value")
    comps = {
        "market_size": size_component((facts.get("import_usd") or {}).get("value") or 0) if facts else None,
        "trend": trend_component((facts.get("cagr") or {}).get("value")),
        "share_gap": None if share_v is None else _clip(1 - share_v),
        "regulatory": regulatory_component(required),
        "margin": margin_component(margin["margin"] if margin else None),
    }
    score, used_w = weighted_score(comps, w)
    return {"country": country, "country_name": name, "score": score if facts else None,
            "components": {k: (round(v, 3) if v is not None else None) for k, v in comps.items()},
            "weights_used": used_w, "facts": facts, "required_packaging_items": required,
            "margin": margin, "live_data": live, "notes": notes}


def rank_countries(hs_code: str, commodity: str, hpp_idr_kg: Optional[float] = None,
                   market_price_usd_kg: Optional[float] = None, tariff_pct: float = 0.0,
                   countries: Optional[list] = None, top_n: int = 5) -> dict:
    hs6 = re.sub(r"\D", "", hs_code or "")[:6]
    if len(hs6) < 6:
        raise ValueError("HS Code harus minimal 6 digit.")
    countries = countries or list(CANDIDATES)
    w = weights()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda c: analyze_country(c, hs6, commodity, hpp_idr_kg, market_price_usd_kg,
                                                          tariff_pct, w), countries))
    scored = sorted([r for r in results if r["score"] is not None], key=lambda r: (-r["score"], r["country"]))
    return {"hs6": hs6, "commodity": commodity, "weights": w, "method": "weighted_formula",
            "method_note": "Skor peluang = rumus tertimbang dari komponen yang bisa dijelaskan, bukan model ML.",
            "top": scored[:top_n], "no_data": [r["country_name"] for r in results if r["score"] is None],
            "any_fallback": any(not r["live_data"] for r in scored[:top_n])}


def ai_summary(result: dict) -> Optional[str]:
    """Ringkasan Gemini (fallback OpenAI) yang hanya boleh memakai angka yang diberikan."""
    from app.services.nego_service import _call_gemini
    slim = [{"negara": r["country_name"], "skor": r["score"], "komponen": r["components"],
             "impor_usd": (r["facts"].get("import_usd") or {}).get("value"),
             "tahun": (r["facts"].get("import_usd") or {}).get("year"),
             "pangsa_indonesia": (r["facts"].get("idn_share") or {}).get("value"),
             "cagr": (r["facts"].get("cagr") or {}).get("value"),
             "margin": (r.get("margin") or {}).get("margin"), "data_live": r["live_data"]} for r in result["top"]]
    prompt = ("Tulis ringkasan 3-4 kalimat Bahasa Indonesia sederhana untuk UMKM tentang negara tujuan terbaik "
              f"untuk {result['commodity']} (HS {result['hs6']}). GUNAKAN HANYA angka di JSON berikut; jangan "
              "menambah angka, persentase, atau fakta baru. Jika data_live=false sebut bahwa data adalah cadangan.\n"
              + json.dumps(slim, ensure_ascii=False))
    return _call_gemini(prompt, max_tokens=400)
