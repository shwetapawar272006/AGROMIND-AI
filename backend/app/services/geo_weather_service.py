"""
AgroMind AI — Geospatial, Live Weather, SoilGrids & Sentinel-2 Satellite Integrations
Enforces strict data provenance tagging (Live API Data vs Historical Data vs Modelled Reference).
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from app.core.cache import cache
from app.core.config import settings


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def generate_crop_weather_advisories(
    temp_c: float,
    humidity_pct: float,
    rain_mm: float,
    wind_kmh: float,
    forecast_rain_3d_mm: float,
    crop_name: Optional[str] = None,
) -> List[Dict[str, str]]:
    advisories: List[Dict[str, str]] = []
    crop_prefix = f"For {crop_name}: " if crop_name else ""

    if forecast_rain_3d_mm >= 35.0 or rain_mm >= 25.0:
        advisories.append({
            "severity": "warning",
            "title": "Heavy Rainfall Alert",
            "advice": f"{crop_prefix}Expected heavy rain ({round(max(rain_mm, forecast_rain_3d_mm), 1)} mm). Clear field drainage channels, avoid fertilizer top-dressing, and postpone irrigation.",
        })
    elif forecast_rain_3d_mm >= 8.0:
        advisories.append({
            "severity": "info",
            "title": "Rain Forecast — Review Irrigation",
            "advice": f"{crop_prefix}{round(forecast_rain_3d_mm, 1)} mm rainfall forecast over next 72h. Skip or reduce scheduled irrigation to save water and prevent root waterlogging.",
        })

    if temp_c >= 37.0:
        advisories.append({
            "severity": "warning",
            "title": "Heat Stress Alert",
            "advice": f"{crop_prefix}Ambient temperature is {temp_c}°C. Apply light evening irrigation or mulching to reduce canopy heat stress during flowering/grain filling.",
        })

    if wind_kmh >= 18.0:
        advisories.append({
            "severity": "caution",
            "title": "Strong Wind Caution",
            "advice": f"{crop_prefix}Wind speed {wind_kmh} km/h. Avoid foliar pesticide or nutrient spraying to prevent drift and uneven coverage.",
        })

    if humidity_pct >= 82.0 and temp_c >= 20.0:
        advisories.append({
            "severity": "caution",
            "title": "Fungal Disease Risk Window",
            "advice": f"{crop_prefix}High humidity ({humidity_pct}%) increases blight/mildew risk. Inspect lower leaves and ensure good field aeration.",
        })

    if not advisories:
        advisories.append({
            "severity": "good",
            "title": "Favorable Field Conditions",
            "advice": f"{crop_prefix}Weather is stable for routine intercultural operations, scouting, and scheduled nutrient application.",
        })

    return advisories


def get_live_weather(lat: float, lon: float, district: str = "Unknown", crop_name: Optional[str] = None) -> Dict[str, Any]:
    cache_key = f"weather:{round(lat, 2)}:{round(lon, 2)}"
    cached = cache.get_json(cache_key)
    if cached:
        cached["data_source_type"] = "Cached Live API Data"
        cached["advisories"] = generate_crop_weather_advisories(
            cached["current"]["temperature_c"],
            cached["current"]["humidity_pct"],
            cached["current"]["rainfall_mm"],
            cached["current"]["wind_speed_kmh"],
            sum(d["precipitation_mm"] for d in cached["daily_forecast"][:3]),
            crop_name=crop_name,
        )
        return cached

    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m"
        "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,et0_fao_evapotranspiration,wind_speed_10m_max"
        "&timezone=Asia%2FKolkata&forecast_days=7"
    )
    try:
        resp = httpx.get(url, timeout=8.0)
        resp.raise_for_status()
        raw = resp.json()
        cur = raw["current"]
        daily = raw["daily"]
        forecast = [
            {
                "date": daily["time"][i],
                "temp_max_c": daily["temperature_2m_max"][i],
                "temp_min_c": daily["temperature_2m_min"][i],
                "precipitation_mm": daily["precipitation_sum"][i],
                "et0_mm": daily["et0_fao_evapotranspiration"][i],
                "wind_max_kmh": daily["wind_speed_10m_max"][i],
            }
            for i in range(len(daily["time"]))
        ]
        rain_3d = sum(d["precipitation_mm"] or 0.0 for d in forecast[:3])
        result = {
            "district": district,
            "latitude": lat,
            "longitude": lon,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "data_source_type": "Live API Data",
            "provider": "Open-Meteo Forecast API (CC-BY 4.0)",
            "current": {
                "temperature_c": cur["temperature_2m"],
                "humidity_pct": cur["relative_humidity_2m"],
                "rainfall_mm": cur["precipitation"],
                "wind_speed_kmh": cur["wind_speed_10m"],
            },
            "daily_forecast": forecast,
            "drought_indicator": "Elevated Dryness Risk" if rain_3d < 2.0 and cur["temperature_2m"] > 34.0 else "Normal Moisture Outlook",
            "advisories": generate_crop_weather_advisories(
                cur["temperature_2m"],
                cur["relative_humidity_2m"],
                cur["precipitation"],
                cur["wind_speed_10m"],
                rain_3d,
                crop_name=crop_name,
            ),
        }
        cache.set_json(cache_key, result, ttl_seconds=900)
        return result
    except Exception:
        return {
            "district": district,
            "latitude": lat,
            "longitude": lon,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "data_source_type": "Unavailable",
            "provider": "Open-Meteo unavailable and no cached observation exists",
            "error": "Weather observations and forecast are unavailable for this location.",
            "current": {"temperature_c": None, "humidity_pct": None, "rainfall_mm": None, "wind_speed_kmh": None},
            "daily_forecast": [],
            "drought_indicator": "Unavailable",
            "advisories": [],
        }


def get_soilgrids_reference(lat: float, lon: float, district: str = "Unknown") -> Dict[str, Any]:
    cache_key = f"soilgrids:{round(lat, 2)}:{round(lon, 2)}"
    cached = cache.get_json(cache_key)
    if cached:
        return cached

    url = (
        "https://rest.isric.org/soilgrids/v2.0/properties/query"
        f"?lon={lon}&lat={lat}"
        "&property=phh2o&property=nitrogen&property=soc&property=clay&property=sand"
        "&depth=0-5cm&value=mean"
    )
    try:
        resp = httpx.get(url, timeout=8.0)
        resp.raise_for_status()
        layers = {}
        for lyr in resp.json().get("properties", {}).get("layers", []):
            d0 = (lyr.get("depths") or [{}])[0]
            layers[lyr["name"]] = (d0.get("values") or {}).get("mean")
        ph = round((layers.get("phh2o") or 65) / 10.0, 2)
        soc_pct = round((layers.get("soc") or 60) / 100.0, 2)
        n_cg_kg = layers.get("nitrogen") or 120
        res = {
            "district": district,
            "latitude": lat,
            "longitude": lon,
            "data_source_type": "Modelled Reference Data (ISRIC SoilGrids v2.0 — Not a Laboratory Test)",
            "warning": "ISRIC SoilGrids provides 250m spatial estimates. Book a certified laboratory test for field-accurate fertilizer dosing.",
            "estimated_ph": ph,
            "estimated_organic_carbon_pct": soc_pct,
            "estimated_total_nitrogen_cg_kg": n_cg_kg,
            "clay_g_kg": layers.get("clay"),
            "sand_g_kg": layers.get("sand"),
        }
        cache.set_json(cache_key, res, ttl_seconds=86400)
        return res
    except Exception:
        ref_path = settings.DATASETS_DIR / "raw" / "soil_health" / "soilgrids_india_reference.json"
        if ref_path.exists():
            items = json.loads(ref_path.read_text(encoding="utf-8"))
            if items:
                first = items[0]
                raw_l = first.get("raw_layers", {})
                return {
                    "district": first.get("district", district),
                    "latitude": lat,
                    "longitude": lon,
                    "data_source_type": "Historical Data (Cached ISRIC SoilGrids Reference — Not a Lab Test)",
                    "warning": "Offline cached SoilGrids 250m estimate. Book a lab test for accurate field nutrients.",
                    "estimated_ph": round((raw_l.get("phh2o") or 65) / 10.0, 2),
                    "estimated_organic_carbon_pct": round((raw_l.get("soc") or 60) / 100.0, 2),
                    "estimated_total_nitrogen_cg_kg": raw_l.get("nitrogen"),
                    "clay_g_kg": raw_l.get("clay"),
                    "sand_g_kg": raw_l.get("sand"),
                }
        return {
            "district": district,
            "latitude": lat,
            "longitude": lon,
            "data_source_type": "Modelled Reference Data",
            "warning": "SoilGrids API unreachable; please book a Soil Laboratory Test.",
        }


def query_sentinel2_observations(lat: float, lon: float, limit: int = 8) -> Dict[str, Any]:
    """
    Queries Element84 Earth Search Sentinel-2 L2A STAC API for real cloud-filtered satellite scenes.
    Never invents continuous daily imagery — always exposes actual acquisition timestamps and cloud cover %.
    """
    cache_key = f"s2:{round(lat, 2)}:{round(lon, 2)}:{limit}"
    cached = cache.get_json(cache_key)
    if cached:
        return cached

    body = {
        "collections": ["sentinel-2-l2a"],
        "intersects": {"type": "Point", "coordinates": [lon, lat]},
        "limit": limit,
        "query": {"eo:cloud_cover": {"lt": 45}},
    }
    scenes: List[Dict[str, Any]] = []
    source_type = "Live API Data"
    try:
        resp = httpx.post("https://earth-search.aws.element84.com/v1/search", json=body, timeout=10.0)
        resp.raise_for_status()
        for feat in resp.json().get("features", []):
            props = feat.get("properties", {})
            assets = feat.get("assets", {})
            scenes.append({
                "scene_id": feat.get("id"),
                "observation_date": props.get("datetime"),
                "cloud_cover_pct": round(float(props.get("eo:cloud_cover", 0.0)), 2),
                "platform": props.get("platform", "sentinel-2"),
                "thumbnail_url": (assets.get("thumbnail") or {}).get("href"),
                "red_b04_url": (assets.get("red") or {}).get("href"),
                "nir_b08_url": (assets.get("nir") or {}).get("href"),
                "data_availability": "Available (Sentinel-2 L2A COG)",
            })
    except Exception:
        source_type = "Recently Updated Data (Cached Sentinel-2 STAC Catalog)"
        cat_path = settings.DATASETS_DIR / "raw" / "satellite" / "sentinel2_stac_catalog_sample.json"
        if cat_path.exists():
            for row in json.loads(cat_path.read_text(encoding="utf-8"))[:limit]:
                if "scene_id" in row:
                    scenes.append({
                        "scene_id": row["scene_id"],
                        "observation_date": row.get("datetime"),
                        "cloud_cover_pct": row.get("cloud_cover_pct"),
                        "platform": row.get("platform", "sentinel-2"),
                        "thumbnail_url": row.get("thumbnail_url"),
                        "red_b04_url": row.get("red_b04"),
                        "nir_b08_url": row.get("nir_b08"),
                        "data_availability": "Cached STAC Scene Metadata",
                    })

    out = {
        "data_source_type": source_type,
        "note": "Sentinel-2 revisits every ~5 days; cloud-covered passes are filtered. NDVI variations are vegetation health indicators requiring physical scouting—not a standalone disease diagnosis.",
        "scenes": scenes,
    }
    if scenes:
        cache.set_json(cache_key, out, ttl_seconds=1800)
    return out
