"""
AgroMind AI — Incremental Data Refresh Script
Fetches latest weather/ET0 observations, optional live data.gov.in mandi prices (if DATA_GOV_API_KEY is set),
and recent Sentinel-2 STAC catalog entries, updating datasets/raw/ and validation reports.
"""

from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

RAW_DIR = ROOT_DIR / "datasets" / "raw"
INDIAN_DISTRICTS = [
    {"district": "Bengaluru Rural", "state": "Karnataka", "lat": 13.2846, "lon": 77.6078},
    {"district": "Mandya", "state": "Karnataka", "lat": 12.5218, "lon": 76.8951},
    {"district": "Nashik", "state": "Maharashtra", "lat": 19.9975, "lon": 73.7898},
    {"district": "Ludhiana", "state": "Punjab", "lat": 30.9010, "lon": 75.8573},
    {"district": "Indore", "state": "Madhya Pradesh", "lat": 22.7196, "lon": 75.8577},
    {"district": "Guntur", "state": "Andhra Pradesh", "lat": 16.3067, "lon": 80.4365},
]


def refresh_live_weather() -> int:
    rows = []
    for loc in INDIAN_DISTRICTS:
        url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={loc['lat']}&longitude={loc['lon']}"
            "&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m"
            "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,et0_fao_evapotranspiration"
            "&timezone=Asia%2FKolkata&forecast_days=7"
        )
        r = requests.get(url, timeout=20)
        if r.ok:
            rows.append({"district": loc["district"], "state": loc["state"], "fetched_at": datetime.now(timezone.utc).isoformat(), "payload": r.json()})
    out = RAW_DIR / "weather" / "live_open_meteo_snapshot.json"
    out.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return len(rows)


def refresh_live_agmarknet_if_key() -> str:
    api_key = os.getenv("DATA_GOV_API_KEY", "").strip()
    if not api_key:
        return "Skipped live data.gov.in fetch (DATA_GOV_API_KEY not set in .env). Historical AGMARKNET dataset remains active."
    url = f"https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070?api-key={api_key}&format=json&limit=200"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    records = resp.json().get("records", [])
    out = RAW_DIR / "market_prices" / "live_agmarknet_latest.json"
    out.write_text(json.dumps({"fetched_at": datetime.now(timezone.utc).isoformat(), "records": records}, indent=2), encoding="utf-8")
    return f"Fetched {len(records)} live mandi records from data.gov.in."


def main() -> None:
    w_count = refresh_live_weather()
    m_msg = refresh_live_agmarknet_if_key()
    print(f"Live weather snapshot updated for {w_count} districts.")
    print(m_msg)


if __name__ == "__main__":
    main()
