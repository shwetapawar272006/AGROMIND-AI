"""Rebuild tabular artifacts with NumPy-only estimators for stable cross-version loading.

Run after dependencies are installed: python scripts/retrain_portable_models.py
The dataset splits and feature definitions mirror scripts/train_models.py.
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.ml.tabular_models import (  # noqa: E402
    NumpyDecisionTreeClassifier,
    NumpyRidgeRegressor,
    compute_classification_metrics,
    compute_regression_metrics,
)

PROCESSED = ROOT / "datasets" / "processed"
MODELS = ROOT / "trained_models"
REGISTRY_PATH = MODELS / "model_registry.json"


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def dump_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def train_crop() -> dict[str, Any]:
    tr = rows(PROCESSED / "crop_recommendation/train.csv")
    te = rows(PROCESSED / "crop_recommendation/test.csv")
    features = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
    classes = sorted({r["label"] for r in tr})
    labels = {label: i for i, label in enumerate(classes)}
    Xtr = np.asarray([[float(r[f]) for f in features] for r in tr], dtype=np.float32)
    ytr = np.asarray([labels[r["label"]] for r in tr], dtype=np.int64)
    Xte = np.asarray([[float(r[f]) for f in features] for r in te], dtype=np.float32)
    yte = np.asarray([labels[r["label"]] for r in te], dtype=np.int64)
    model = NumpyDecisionTreeClassifier(max_depth=12, min_samples_split=4).fit(Xtr, ytr)
    metrics = compute_classification_metrics(yte, model.predict(Xte), len(classes))
    path = MODELS / "crop_recommendation"
    joblib.dump({"model": model, "model_name": "NumpyDecisionTreeClassifier", "classes": classes, "features": features}, path / "crop_model.joblib")
    dump_json(path / "metrics.json", {"best_model": "NumpyDecisionTreeClassifier", "classes": classes, "test_samples": len(yte), **metrics})
    return meta("Crop Recommendation (NumpyDecisionTreeClassifier)", "trained_models/crop_recommendation/crop_model.joblib", "datasets/processed/crop_recommendation/{train,val,test}.csv", features, metrics)


def train_fertilizer() -> dict[str, Any]:
    tr = rows(PROCESSED / "fertilizer/train.csv")
    te = rows(PROCESSED / "fertilizer/test.csv")
    soils = sorted({r["soil_type"] for r in tr})
    crops = sorted({r["crop_type"] for r in tr})
    classes = sorted({r["fertilizer_name"] for r in tr})
    soil_map = {v: i for i, v in enumerate(soils)}
    crop_map = {v: i for i, v in enumerate(crops)}
    class_map = {v: i for i, v in enumerate(classes)}

    def xy(data):
        X = np.asarray([[float(r["temperature"]), float(r["humidity"]), float(r["moisture"]), soil_map.get(r["soil_type"], 0), crop_map.get(r["crop_type"], 0), float(r["nitrogen"]), float(r["potassium"]), float(r["phosphorus"])] for r in data], dtype=np.float32)
        y = np.asarray([class_map[r["fertilizer_name"]] for r in data], dtype=np.int64)
        return X, y
    Xtr, ytr = xy(tr)
    Xte, yte = xy(te)
    model = NumpyDecisionTreeClassifier(max_depth=8, min_samples_split=2).fit(Xtr, ytr)
    metrics = compute_classification_metrics(yte, model.predict(Xte), len(classes))
    features = ["temperature", "humidity", "moisture", "soil_type", "crop_type", "nitrogen", "potassium", "phosphorus"]
    path = MODELS / "fertilizer_recommendation"
    joblib.dump({"model": model, "model_name": "NumpyDecisionTreeClassifier", "classes": classes, "soil_map": soil_map, "crop_map": crop_map}, path / "fertilizer_model.joblib")
    dump_json(path / "metrics.json", {"best_model": "NumpyDecisionTreeClassifier", "classes": classes, "test_samples": len(yte), **metrics})
    return meta("Fertilizer Recommendation (NumpyDecisionTreeClassifier)", "trained_models/fertilizer_recommendation/fertilizer_model.joblib", "datasets/processed/fertilizer/{train,val,test}.csv", features, metrics)


def train_yield() -> dict[str, Any]:
    tr = rows(PROCESSED / "crop_yield/train.csv")
    te = rows(PROCESSED / "crop_yield/test.csv")
    states = sorted({r["state"] for r in tr})
    seasons = sorted({r["season"] for r in tr})
    crops = sorted({r["crop"] for r in tr})
    state_map = {v: i + 1 for i, v in enumerate(states)}
    season_map = {v: i + 1 for i, v in enumerate(seasons)}
    crop_map = {v: i + 1 for i, v in enumerate(crops)}
    crop_values: dict[str, list[float]] = {}
    district_crop_values: dict[str, list[float]] = {}
    for r in tr:
        y = float(r["yield_tonnes_per_ha"])
        crop_values.setdefault(r["crop"], []).append(y)
        district_crop_values.setdefault(f"{r['district']}|{r['crop']}", []).append(y)
    global_mean = float(np.mean([float(r["yield_tonnes_per_ha"]) for r in tr]))
    crop_mean = {k: float(np.mean(v)) for k, v in crop_values.items()}
    district_crop_mean = {k: float(np.mean(v)) for k, v in district_crop_values.items()}

    def xy(data):
        X, y = [], []
        for r in data:
            cm = crop_mean.get(r["crop"], global_mean)
            dcm = district_crop_mean.get(f"{r['district']}|{r['crop']}", cm)
            X.append([state_map.get(r["state"], 0), season_map.get(r["season"], 0), crop_map.get(r["crop"], 0), np.log1p(float(r["area_ha"])), float(r["state_temp_c"]), float(r["state_humidity_pct"]), float(r["state_annual_rain_mm"]), cm, dcm])
            y.append(float(r["yield_tonnes_per_ha"]))
        return np.asarray(X, dtype=np.float32), np.asarray(y, dtype=np.float32)
    Xtr, ytr = xy(tr)
    Xte, yte = xy(te)
    model = NumpyRidgeRegressor(alpha=5.0).fit(Xtr, ytr)
    pred = np.clip(model.predict(Xte), 0.05, None)
    metrics = compute_regression_metrics(yte, pred)
    uncertainty = round(float(np.percentile(np.abs(yte - pred) / np.maximum(pred, 0.5), 75) * 100.0), 1)
    features = ["state", "season", "crop", "log_area_ha", "state_temp_c", "state_humidity_pct", "state_annual_rain_mm", "historical_crop_mean", "historical_district_crop_mean"]
    path = MODELS / "crop_yield"
    joblib.dump({"model": model, "model_name": "NumpyRidgeRegressor", "state_map": state_map, "season_map": season_map, "crop_map": crop_map, "crop_mean_map": crop_mean, "dist_crop_mean_map": district_crop_mean, "global_mean": global_mean, "uncertainty_pct": uncertainty}, path / "yield_model.joblib")
    dump_json(path / "metrics.json", {"best_model": "NumpyRidgeRegressor", "test_samples": len(yte), "uncertainty_p75_pct": uncertainty, **metrics})
    return meta("Crop Yield Prediction (NumpyRidgeRegressor)", "trained_models/crop_yield/yield_model.joblib", "datasets/processed/crop_yield/{train,val,test}.csv", features, {**metrics, "uncertainty_p75_pct": uncertainty, "test_samples": len(yte)})


def market_xy(data, crop_map, state_map):
    X, y_price, y_demand = [], [], []
    for r in data:
        month = int(r["month"])
        lag1, lag3, lag7, roll7 = (float(r[k]) for k in ("lag_1_modal", "lag_3_modal", "lag_7_modal", "rolling_7_mean"))
        arrivals = float(r["arrivals_tonnes"])
        target = float(r["target_modal_price"])
        X.append([crop_map.get(r["crop"], 0), state_map.get(r["state"], 0), np.sin(2*np.pi*month/12), np.cos(2*np.pi*month/12), lag1, lag3, lag7, roll7, np.log1p(max(0.0, arrivals)), lag1-lag7])
        y_price.append(target)
        delta = (target-roll7)/max(roll7,1.0)
        y_demand.append(2 if delta > .02 else (0 if delta < -.02 else 1))
    return np.asarray(X,dtype=np.float32),np.asarray(y_price,dtype=np.float32),np.asarray(y_demand,dtype=np.int64)


def train_market() -> tuple[dict[str, Any], dict[str, Any]]:
    tr = rows(PROCESSED / "market_prices/train.csv")
    te = rows(PROCESSED / "market_prices/test.csv")
    crop_map = {v: i+1 for i,v in enumerate(sorted({r["crop"] for r in tr}))}
    state_map = {v: i+1 for i,v in enumerate(sorted({r["state"] for r in tr}))}
    Xtr, ytr, ydtr = market_xy(tr,crop_map,state_map)
    Xte, yte, ydte = market_xy(te,crop_map,state_map)
    price_model = NumpyRidgeRegressor(alpha=1.0).fit(Xtr,ytr)
    price_pred = np.clip(price_model.predict(Xte),100,None)
    price_metrics = compute_regression_metrics(yte,price_pred)
    price_dir=MODELS/"price_forecasting"
    joblib.dump({"model":price_model,"model_name":"NumpyRidgeRegressor","crop_map":crop_map,"state_map":state_map},price_dir/"price_model.joblib")
    dump_json(price_dir/"metrics.json",{"best_model":"NumpyRidgeRegressor","test_samples":len(yte),**price_metrics})
    # Fixed-seed sample bounds the Python/NumPy tree fit while retaining a reproducible training split.
    rng=np.random.default_rng(42)
    sample_idx=rng.choice(len(Xtr),size=min(5000,len(Xtr)),replace=False)
    demand_model=NumpyDecisionTreeClassifier(max_depth=8,min_samples_split=40).fit(Xtr[sample_idx],ydtr[sample_idx])
    demand_pred=demand_model.predict(Xte)
    demand_metrics=compute_classification_metrics(ydte,demand_pred,3)
    demand_dir=MODELS/"demand_forecasting"
    joblib.dump({"model":demand_model,"classes":["Low","Moderate","High"],"crop_map":crop_map,"state_map":state_map},demand_dir/"demand_model.joblib")
    dump_json(demand_dir/"metrics.json",{"best_model":"NumpyDecisionTreeClassifier","test_samples":len(ydte),**demand_metrics})
    price_meta=meta("Mandi Price Forecasting (NumpyRidgeRegressor)","trained_models/price_forecasting/price_model.joblib","datasets/processed/market_prices/{train,val,test}.csv",["crop","state","month_sin","month_cos","lag_1_modal","lag_3_modal","lag_7_modal","rolling_7_mean","log_arrivals","momentum_7d"],{**price_metrics,"test_samples":len(yte)})
    demand_meta=meta("Market Demand Regime Classifier (NumpyDecisionTreeClassifier)","trained_models/demand_forecasting/demand_model.joblib","datasets/processed/market_prices/{train,val,test}.csv",["crop","state","month_sin","month_cos","lag_1_modal","lag_3_modal","lag_7_modal","rolling_7_mean","log_arrivals","momentum_7d"],{**{k:v for k,v in demand_metrics.items() if k!="confusion_matrix"},"test_samples":len(ydte)})
    return price_meta,demand_meta


def train_irrigation() -> dict[str, Any]:
    tr=rows(PROCESSED/"irrigation/train.csv")
    te=rows(PROCESSED/"irrigation/test.csv")
    def xy(data):
        X=[];y=[]
        for r in data:
            m=int(r["month"])
            X.append([np.sin(2*np.pi*m/12),np.cos(2*np.pi*m/12),float(r["temp_mean_c"]),float(r["precipitation_mm"]),float(r["wind_max_kmh"])])
            y.append(float(r["et0_fao_mm"]))
        return np.asarray(X,dtype=np.float32),np.asarray(y,dtype=np.float32)
    Xtr,ytr=xy(tr);Xte,yte=xy(te)
    model=NumpyRidgeRegressor(alpha=1.0).fit(Xtr,ytr)
    pred=np.clip(model.predict(Xte),.1,None)
    metrics=compute_regression_metrics(yte,pred)
    path=MODELS/"irrigation"
    joblib.dump({"model":model},path/"irrigation_model.joblib")
    dump_json(path/"metrics.json",{"best_model":"NumpyRidgeRegressor","test_samples":len(yte),**metrics})
    return meta("FAO-ET0 Water Demand Surrogate (NumpyRidgeRegressor)","trained_models/irrigation/irrigation_model.joblib","datasets/processed/irrigation/{train,val,test}.csv",["month_sin","month_cos","temp_mean_c","precipitation_mm","wind_max_kmh"],{**metrics,"test_samples":len(yte)})


def meta(name: str, artifact: str, dataset: str, features: list[str], metrics: dict[str, Any]) -> dict[str, Any]:
    return {"model_name":name,"model_version":"1.1.0","dataset_version":"1.0.0","training_date":datetime.now(timezone.utc).date().isoformat(),"training_dataset":dataset,"training_dataset_license_note":"Dataset files were already present locally; review original source terms before redistribution.","evaluation_metrics":metrics,"features":features,"known_limitations":"Portable NumPy estimator retrained with the recorded training split and evaluated on the held-out test split. It does not replace field validation or domain expert review.","artifact_path":artifact}


def main() -> None:
    results=[train_crop(),train_fertilizer(),train_yield(),*train_market(),train_irrigation()]
    old=json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    retained=[m for m in old if m["artifact_path"] in {"trained_models/disease_detection/disease_cnn.pt","trained_models/pest_detection/pest_cnn.pt"}]
    REGISTRY_PATH.write_text(json.dumps(results+retained,indent=2)+"\n",encoding="utf-8")
    try:
        from app.database.session import SessionLocal
        from app.models.models import ModelRegistry
        db=SessionLocal()
        try:
            for item in results:
                row=db.query(ModelRegistry).filter(ModelRegistry.artifact_path==item["artifact_path"]).first()
                if row:
                    for key,value in item.items(): setattr(row,key,value)
            db.commit()
        finally:
            db.close()
    except Exception as error:
        print(f"Note: model table sync skipped: {error}")
    print(f"Rebuilt {len(results)} tabular artifacts on existing train/test splits; registry has {len(results)+len(retained)} models.")


if __name__ == "__main__":
    main()
