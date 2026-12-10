"""
AgroMind AI — Centralized Dataset Preprocessing & Train/Val/Test Splitting Script
Reads datasets/raw/, performs deduplication, missing-value cleaning, unit normalization,
feature engineering, and strict leakage-free train/val/test splits into datasets/processed/.
Updates datasets/metadata/dataset_registry.json with preprocessing status.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "datasets" / "raw"
PROC_DIR = ROOT_DIR / "datasets" / "processed"
META_DIR = ROOT_DIR / "datasets" / "metadata"
PROC_DIR.mkdir(parents=True, exist_ok=True)


def stratified_split_indices(labels: List[str], seed: int = 42) -> Tuple[List[int], List[int], List[int]]:
    rng = np.random.default_rng(seed)
    by_cls: Dict[str, List[int]] = defaultdict(list)
    for idx, lbl in enumerate(labels):
        by_cls[lbl].append(idx)

    train_idx, val_idx, test_idx = [], [], []
    for cls in sorted(by_cls.keys()):
        idxs = np.array(by_cls[cls])
        rng.shuffle(idxs)
        n = len(idxs)
        n_train = max(1, int(0.70 * n))
        n_val = max(1, int(0.15 * n))
        train_idx.extend(idxs[:n_train].tolist())
        val_idx.extend(idxs[n_train:n_train + n_val].tolist())
        test_idx.extend(idxs[n_train + n_val:].tolist())
    return train_idx, val_idx, test_idx


def write_csv(path: Path, header: List[str], rows: List[List[Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def preprocess_crop_recommendation() -> Dict[str, Any]:
    src = RAW_DIR / "crop_recommendation" / "Crop_recommendation.csv"
    with src.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        seen = set()
        cleaned = []
        for r in reader:
            try:
                vals = (
                    round(float(r["N"]), 3),
                    round(float(r["P"]), 3),
                    round(float(r["K"]), 3),
                    round(float(r["temperature"]), 3),
                    round(float(r["humidity"]), 3),
                    round(float(r["ph"]), 3),
                    round(float(r["rainfall"]), 3),
                    r["label"].strip().lower(),
                )
            except Exception:
                continue
            if vals in seen:
                continue
            seen.add(vals)
            cleaned.append(list(vals))

    header = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall", "label"]
    labels = [r[-1] for r in cleaned]
    tr, va, te = stratified_split_indices(labels)
    out = PROC_DIR / "crop_recommendation"
    write_csv(out / "train.csv", header, [cleaned[i] for i in tr])
    write_csv(out / "val.csv", header, [cleaned[i] for i in va])
    write_csv(out / "test.csv", header, [cleaned[i] for i in te])
    return {"train": len(tr), "val": len(va), "test": len(te), "classes": len(set(labels))}


def preprocess_fertilizer() -> Dict[str, Any]:
    src = RAW_DIR / "fertilizer" / "Fertilizer_Prediction.csv"
    with src.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        # Normalize column names across common variants (Temparature vs Temperature, Phosphorous vs Phosphorus)
        cleaned = []
        seen = set()
        for r in reader:
            norm = {k.strip().lower(): v.strip() for k, v in r.items()}
            try:
                row = (
                    float(norm.get("temparature") or norm.get("temperature")),
                    float(norm["humidity"]),
                    float(norm["moisture"]),
                    norm["soil type"],
                    norm["crop type"],
                    float(norm["nitrogen"]),
                    float(norm["potassium"]),
                    float(norm.get("phosphorous") or norm.get("phosphorus")),
                    norm["fertilizer name"],
                )
            except Exception:
                continue
            if row in seen:
                continue
            seen.add(row)
            cleaned.append(list(row))

    header = ["temperature", "humidity", "moisture", "soil_type", "crop_type", "nitrogen", "potassium", "phosphorus", "fertilizer_name"]
    labels = [r[-1] for r in cleaned]
    tr, va, te = stratified_split_indices(labels)
    out = PROC_DIR / "fertilizer"
    write_csv(out / "train.csv", header, [cleaned[i] for i in tr])
    write_csv(out / "val.csv", header, [cleaned[i] for i in va])
    write_csv(out / "test.csv", header, [cleaned[i] for i in te])
    return {"train": len(tr), "val": len(va), "test": len(te), "classes": len(set(labels))}


def preprocess_crop_yield() -> Dict[str, Any]:
    src = RAW_DIR / "crop_production" / "crop_production.csv"
    # Build state climate averages from NASA POWER raw file to enrich yield features
    nasa_path = RAW_DIR / "weather" / "nasa_power_india_districts.csv"
    state_climate: Dict[str, Tuple[float, float, float]] = {}
    if nasa_path.exists():
        acc: Dict[str, List[Tuple[float, float, float]]] = defaultdict(list)
        with nasa_path.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                acc[r["state"].strip().lower()].append((float(r["temp_c"]), float(r["humidity_pct"]), float(r["rainfall_mm"])))
        for st, vals in acc.items():
            arr = np.array(vals)
            state_climate[st] = (float(np.mean(arr[:, 0])), float(np.mean(arr[:, 1])), float(np.sum(arr[:, 2]) / 2.0))

    default_clim = (26.5, 65.0, 950.0)
    rows_train, rows_val, rows_test = [], [], []
    seen = set()

    with src.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        for r in csv.DictReader(f):
            try:
                state = r["State_Name"].strip()
                district = r["District_Name"].strip()
                year = int(float(r["Crop_Year"]))
                season = r["Season"].strip()
                crop = r["Crop"].strip()
                area = float(r["Area"])
                prod = float(r["Production"])
            except Exception:
                continue
            if area <= 1.0 or prod <= 0.0:
                continue
            yield_t_ha = prod / area
            # Remove clear data-entry outliers (> 250 tonnes/ha, e.g., coconuts reported as nuts)
            if yield_t_ha > 120.0:
                continue
            key = (state, district, year, season, crop)
            if key in seen:
                continue
            seen.add(key)
            t_mean, h_mean, rain_annual = state_climate.get(state.lower(), default_clim)
            rec = [state, district, year, season, crop, round(area, 2), round(t_mean, 2), round(h_mean, 2), round(rain_annual, 2), round(yield_t_ha, 4)]
            # Chronological split: <=2010 train, 2011-2012 val, >=2013 test (no future leakage)
            if year <= 2010:
                rows_train.append(rec)
            elif year <= 2012:
                rows_val.append(rec)
            else:
                rows_test.append(rec)

    header = ["state", "district", "crop_year", "season", "crop", "area_ha", "state_temp_c", "state_humidity_pct", "state_annual_rain_mm", "yield_tonnes_per_ha"]
    out = PROC_DIR / "crop_yield"
    write_csv(out / "train.csv", header, rows_train)
    write_csv(out / "val.csv", header, rows_val)
    write_csv(out / "test.csv", header, rows_test)
    return {"train": len(rows_train), "val": len(rows_val), "test": len(rows_test)}


def preprocess_market_prices() -> Dict[str, Any]:
    src = RAW_DIR / "market_prices" / "agmarknet_india_historical_merged.csv"
    by_series: Dict[Tuple[str, str], List[Tuple[datetime, float, float, float, float]]] = defaultdict(list)

    with src.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        for r in csv.DictReader(f):
            try:
                crop = r["Commodity_Group"].strip()
                state = r["State Name"].strip()
                district = r["District Name"].strip()
                market = r["Market Name"].strip()
                dt_raw = r["Price Date"].strip()
                dt = datetime.strptime(dt_raw, "%d %b %Y")
                arr = float(r.get("Arrivals (Tonnes)") or 0.0)
                pmin = float(r["Min Price (Rs./Quintal)"])
                pmax = float(r["Max Price (Rs./Quintal)"])
                pmodal = float(r["Modal Price (Rs./Quintal)"])
            except Exception:
                continue
            if pmodal <= 0 or pmodal > 50000:
                continue
            by_series[(crop, f"{market}|{district}|{state}")].append((dt, arr, pmin, pmax, pmodal))

    # Create supervised time-series lag records strictly ordered chronologically
    header = [
        "crop", "market", "district", "state", "date", "year", "month",
        "lag_1_modal", "lag_3_modal", "lag_7_modal", "rolling_7_mean",
        "arrivals_tonnes", "min_price", "max_price", "target_modal_price"
    ]
    tr_rows, va_rows, te_rows = [], [], []
    clean_daily_rows = []

    for (crop, loc_key), series in by_series.items():
        series.sort(key=lambda x: x[0])
        # Deduplicate same date
        dedup = []
        last_dt = None
        for item in series:
            if item[0] != last_dt:
                dedup.append(item)
                last_dt = item[0]
        market, district, state = loc_key.split("|", 2)
        for i, (dt, arr, pmin, pmax, pmodal) in enumerate(dedup):
            clean_daily_rows.append([crop, market, district, state, dt.strftime("%Y-%m-%d"), arr, pmin, pmax, pmodal])
            if i < 7:
                continue
            lag1 = dedup[i - 1][4]
            lag3 = dedup[i - 3][4]
            lag7 = dedup[i - 7][4]
            roll7 = float(np.mean([dedup[j][4] for j in range(i - 7, i)]))
            rec = [
                crop, market, district, state, dt.strftime("%Y-%m-%d"), dt.year, dt.month,
                round(lag1, 2), round(lag3, 2), round(lag7, 2), round(roll7, 2),
                round(arr, 2), round(pmin, 2), round(pmax, 2), round(pmodal, 2),
            ]
            # Strict chronological split: <=2015 train, 2016 val, >=2017 test
            if dt.year <= 2015:
                tr_rows.append(rec)
            elif dt.year == 2016:
                va_rows.append(rec)
            else:
                te_rows.append(rec)

    out = PROC_DIR / "market_prices"
    write_csv(out / "clean_daily.csv", ["crop", "market", "district", "state", "date", "arrivals_tonnes", "min_price", "max_price", "modal_price"], clean_daily_rows)
    write_csv(out / "train.csv", header, tr_rows)
    write_csv(out / "val.csv", header, va_rows)
    write_csv(out / "test.csv", header, te_rows)
    return {"clean_daily": len(clean_daily_rows), "train": len(tr_rows), "val": len(va_rows), "test": len(te_rows)}


def preprocess_irrigation() -> Dict[str, Any]:
    src = RAW_DIR / "irrigation" / "open_meteo_et0_soil_moisture.csv"
    rows_tr, rows_va, rows_te = [], [], []
    with src.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            dt = r["date"]
            month = int(dt.split("-")[1])
            t = float(r["temp_mean_c"])
            rain = float(r["precipitation_mm"])
            et0 = float(r["et0_fao_mm"])
            wind = float(r["wind_max_kmh"])
            deficit = max(0.0, round(et0 - 0.8 * rain, 3))
            rec = [r["district"], dt, month, t, rain, wind, et0, deficit]
            if month <= 8:
                rows_tr.append(rec)
            elif month <= 10:
                rows_va.append(rec)
            else:
                rows_te.append(rec)

    header = ["district", "date", "month", "temp_mean_c", "precipitation_mm", "wind_max_kmh", "et0_fao_mm", "net_deficit_mm"]
    out = PROC_DIR / "irrigation"
    write_csv(out / "train.csv", header, rows_tr)
    write_csv(out / "val.csv", header, rows_va)
    write_csv(out / "test.csv", header, rows_te)
    return {"train": len(rows_tr), "val": len(rows_va), "test": len(rows_te)}


def main() -> None:
    summary = {
        "crop_recommendation": preprocess_crop_recommendation(),
        "fertilizer": preprocess_fertilizer(),
        "crop_yield": preprocess_crop_yield(),
        "market_prices": preprocess_market_prices(),
        "irrigation": preprocess_irrigation(),
    }
    print("Preprocessing summary:", json.dumps(summary, indent=2))
    reg_path = META_DIR / "dataset_registry.json"
    if reg_path.exists():
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        for entry in reg:
            if "Crop Recommendation" in entry["dataset_name"]:
                entry["preprocessing_status"] = f"Processed (70/15/15 stratified: {summary['crop_recommendation']})"
            elif "Production" in entry["dataset_name"]:
                entry["preprocessing_status"] = f"Processed (Chronological <=2010/2011-12/>=2013: {summary['crop_yield']})"
            elif "Fertilizer" in entry["dataset_name"]:
                entry["preprocessing_status"] = f"Processed (70/15/15 stratified: {summary['fertilizer']})"
            elif "AGMARKNET" in entry["dataset_name"]:
                entry["preprocessing_status"] = f"Processed (Chronological lag features: {summary['market_prices']})"
            elif "Open-Meteo" in entry["dataset_name"]:
                entry["preprocessing_status"] = f"Processed (Chronological ET0 deficit: {summary['irrigation']})"
        reg_path.write_text(json.dumps(reg, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
