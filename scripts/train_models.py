"""
AgroMind AI — Unified ML & Deep Learning Training Pipeline
Trains all tabular ML models and PyTorch Transfer-Learning CNNs on processed & raw datasets,
evaluates strictly on held-out validation/test sets, saves model artifacts, and updates
trained_models/model_registry.json.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms
import xgboost as xgb

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.ml.tabular_models import (
    NumpyDecisionTreeClassifier,
    NumpyMulticlassSVM,
    NumpyRidgeRegressor,
    compute_classification_metrics,
    compute_regression_metrics,
)

PROC_DIR = ROOT_DIR / "datasets" / "processed"
RAW_DIR = ROOT_DIR / "datasets" / "raw"
MODELS_DIR = ROOT_DIR / "trained_models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)


def load_csv_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def train_crop_recommendation() -> Dict[str, Any]:
    print("\n=== [1/7] Training Crop Recommendation Models (RF, XGBoost, Decision Tree, SVM) ===")
    base = PROC_DIR / "crop_recommendation"
    tr = load_csv_rows(base / "train.csv")
    te = load_csv_rows(base / "test.csv")

    features = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
    classes = sorted({r["label"] for r in tr})
    cls_to_idx = {c: i for i, c in enumerate(classes)}

    def to_xy(rows):
        X = np.array([[float(r[c]) for c in features] for r in rows], dtype=np.float32)
        y = np.array([cls_to_idx[r["label"]] for r in rows], dtype=np.int64)
        return X, y

    X_tr, y_tr = to_xy(tr)
    X_te, y_te = to_xy(te)

    candidates = {
        "XGBoost": xgb.XGBClassifier(n_estimators=160, max_depth=5, learning_rate=0.08, random_state=42, eval_metric="mlogloss"),
        "RandomForest": xgb.XGBRFClassifier(n_estimators=160, max_depth=8, subsample=0.8, colsample_bynode=0.8, random_state=42, eval_metric="mlogloss"),
        "DecisionTree": NumpyDecisionTreeClassifier(max_depth=12, min_samples_split=4),
        "SVM_RBF_RFF": NumpyMulticlassSVM(n_components=300, gamma=0.35, lr=0.12, epochs=280, seed=42),
    }

    results = {}
    best_name, best_f1, best_model = None, -1.0, None
    for name, clf in candidates.items():
        clf.fit(X_tr, y_tr)
        preds = clf.predict(X_te)
        metrics = compute_classification_metrics(y_te, preds, len(classes))
        results[name] = metrics
        print(f"  {name}: acc={metrics['accuracy']} f1={metrics['f1_macro']}")
        if metrics["f1_macro"] > best_f1:
            best_f1 = metrics["f1_macro"]
            best_name = name
            best_model = clf

    out_dir = MODELS_DIR / "crop_recommendation"
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": best_model, "model_name": best_name, "classes": classes, "features": features}, out_dir / "crop_model.joblib")
    (out_dir / "metrics.json").write_text(json.dumps({"best_model": best_name, "classes": classes, "comparison": results}, indent=2), encoding="utf-8")

    return {
        "model_name": f"Crop Recommendation ({best_name})",
        "model_version": "1.0.0",
        "dataset_version": "1.0.0",
        "training_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "evaluation_metrics": {"best_model": best_name, "test_samples": len(y_te), **{k: {m: v for m, v in val.items() if m != "confusion_matrix"} for k, val in results.items()}},
        "features": features,
        "known_limitations": "Trained on 2,200 controlled crop-climate profiles across 22 crops; local soil texture, pests, and market risk are combined separately in the Multi-Factor Decision Engine.",
        "artifact_path": "trained_models/crop_recommendation/crop_model.joblib",
    }


def train_fertilizer_recommendation() -> Dict[str, Any]:
    print("\n=== [2/7] Training Fertilizer Recommendation Model ===")
    base = PROC_DIR / "fertilizer"
    tr = load_csv_rows(base / "train.csv")
    te = load_csv_rows(base / "test.csv")

    soil_types = sorted({r["soil_type"] for r in tr})
    crop_types = sorted({r["crop_type"] for r in tr})
    classes = sorted({r["fertilizer_name"] for r in tr})
    soil_map = {s: i for i, s in enumerate(soil_types)}
    crop_map = {c: i for i, c in enumerate(crop_types)}
    cls_map = {c: i for i, c in enumerate(classes)}

    def to_xy(rows):
        X, y = [], []
        for r in rows:
            X.append([
                float(r["temperature"]),
                float(r["humidity"]),
                float(r["moisture"]),
                float(soil_map.get(r["soil_type"], 0)),
                float(crop_map.get(r["crop_type"], 0)),
                float(r["nitrogen"]),
                float(r["potassium"]),
                float(r["phosphorus"]),
            ])
            y.append(cls_map[r["fertilizer_name"]])
        return np.array(X, dtype=np.float32), np.array(y, dtype=np.int64)

    X_tr, y_tr = to_xy(tr)
    X_te, y_te = to_xy(te)

    candidates = {
        "XGBoost": xgb.XGBClassifier(n_estimators=120, max_depth=4, learning_rate=0.08, random_state=42, eval_metric="mlogloss"),
        "RandomForest": xgb.XGBRFClassifier(n_estimators=120, max_depth=6, random_state=42, eval_metric="mlogloss"),
        "DecisionTree": NumpyDecisionTreeClassifier(max_depth=8, min_samples_split=2),
    }
    results = {}
    best_name, best_acc, best_model = None, -1.0, None
    for name, clf in candidates.items():
        clf.fit(X_tr, y_tr)
        preds = clf.predict(X_te)
        m = compute_classification_metrics(y_te, preds, len(classes))
        results[name] = m
        print(f"  {name}: acc={m['accuracy']} f1={m['f1_macro']}")
        if m["accuracy"] > best_acc:
            best_acc = m["accuracy"]
            best_name = name
            best_model = clf

    out_dir = MODELS_DIR / "fertilizer_recommendation"
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"model": best_model, "model_name": best_name, "classes": classes, "soil_map": soil_map, "crop_map": crop_map},
        out_dir / "fertilizer_model.joblib",
    )
    (out_dir / "metrics.json").write_text(json.dumps({"best_model": best_name, "classes": classes, "comparison": results}, indent=2), encoding="utf-8")

    return {
        "model_name": f"Fertilizer Recommendation ({best_name})",
        "model_version": "1.0.0",
        "dataset_version": "1.0.0",
        "training_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "evaluation_metrics": {"best_model": best_name, "test_samples": len(y_te), **{k: {m: v for m, v in val.items() if m != "confusion_matrix"} for k, val in results.items()}},
        "features": ["temperature", "humidity", "moisture", "soil_type", "crop_type", "nitrogen", "potassium", "phosphorus"],
        "known_limitations": "Dataset contains 99 samples across 7 commercial fertilizer grades; backend combines model output with ICAR soil-test crop response (STCR) guidelines and organic alternatives rather than issuing rigid chemical dosages.",
        "artifact_path": "trained_models/fertilizer_recommendation/fertilizer_model.joblib",
    }


def train_crop_yield() -> Dict[str, Any]:
    print("\n=== [3/7] Training Crop Yield Regression Models (Chronological Holdout >=2013) ===")
    base = PROC_DIR / "crop_yield"
    tr = load_csv_rows(base / "train.csv")
    te = load_csv_rows(base / "test.csv")

    states = sorted({r["state"] for r in tr})
    seasons = sorted({r["season"] for r in tr})
    crops = sorted({r["crop"] for r in tr})
    state_map = {s: i + 1 for i, s in enumerate(states)}
    season_map = {s: i + 1 for i, s in enumerate(seasons)}
    crop_map = {c: i + 1 for i, c in enumerate(crops)}

    # Historical mean yield computed strictly from TRAIN rows (<=2010) to avoid future leakage
    crop_hist: Dict[str, List[float]] = defaultdict(list)
    dist_crop_hist: Dict[Tuple[str, str], List[float]] = defaultdict(list)
    for r in tr:
        yv = float(r["yield_tonnes_per_ha"])
        crop_hist[r["crop"]].append(yv)
        dist_crop_hist[(r["district"], r["crop"])].append(yv)

    global_mean = float(np.mean([float(r["yield_tonnes_per_ha"]) for r in tr]))
    crop_mean_map = {k: float(np.mean(v)) for k, v in crop_hist.items()}
    dist_crop_mean_map = {f"{k[0]}|{k[1]}": float(np.mean(v)) for k, v in dist_crop_hist.items()}

    def to_xy(rows):
        X, y = [], []
        for r in rows:
            c_mean = crop_mean_map.get(r["crop"], global_mean)
            dc_mean = dist_crop_mean_map.get(f"{r['district']}|{r['crop']}", c_mean)
            X.append([
                float(state_map.get(r["state"], 0)),
                float(season_map.get(r["season"], 0)),
                float(crop_map.get(r["crop"], 0)),
                float(np.log1p(float(r["area_ha"]))),
                float(r["state_temp_c"]),
                float(r["state_humidity_pct"]),
                float(r["state_annual_rain_mm"]),
                c_mean,
                dc_mean,
            ])
            y.append(float(r["yield_tonnes_per_ha"]))
        return np.array(X, dtype=np.float32), np.array(y, dtype=np.float32)

    X_tr, y_tr = to_xy(tr)
    X_te, y_te = to_xy(te)

    candidates = {
        "XGBoostRegressor": xgb.XGBRegressor(n_estimators=180, max_depth=6, learning_rate=0.06, subsample=0.85, random_state=42),
        "RandomForestRegressor": xgb.XGBRFRegressor(n_estimators=140, max_depth=8, subsample=0.8, colsample_bynode=0.8, random_state=42),
        "GradientBoostingDepth3": xgb.XGBRegressor(n_estimators=220, max_depth=3, learning_rate=0.05, random_state=42),
        "RidgeRegressor": NumpyRidgeRegressor(alpha=5.0),
    }

    results = {}
    best_name, best_rmse, best_model, best_preds = None, 1e18, None, None
    for name, reg in candidates.items():
        reg.fit(X_tr, y_tr)
        preds = np.clip(reg.predict(X_te), 0.05, None)
        m = compute_regression_metrics(y_te, preds)
        results[name] = m
        print(f"  {name}: RMSE={m['rmse']} MAE={m['mae']} R2={m['r2']}")
        if m["rmse"] < best_rmse:
            best_rmse = m["rmse"]
            best_name = name
            best_model = reg
            best_preds = preds

    rel_errors = np.abs(y_te - best_preds) / np.maximum(best_preds, 0.5)
    uncertainty_pct = round(float(np.percentile(rel_errors, 75) * 100.0), 1)

    out_dir = MODELS_DIR / "crop_yield"
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": best_model,
            "model_name": best_name,
            "state_map": state_map,
            "season_map": season_map,
            "crop_map": crop_map,
            "crop_mean_map": crop_mean_map,
            "dist_crop_mean_map": dist_crop_mean_map,
            "global_mean": global_mean,
            "uncertainty_pct": uncertainty_pct,
        },
        out_dir / "yield_model.joblib",
    )
    (out_dir / "metrics.json").write_text(json.dumps({"best_model": best_name, "uncertainty_p75_pct": uncertainty_pct, "comparison": results}, indent=2), encoding="utf-8")

    return {
        "model_name": f"Crop Yield Prediction ({best_name})",
        "model_version": "1.0.0",
        "dataset_version": "1.0.0",
        "training_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "evaluation_metrics": {"best_model": best_name, "test_samples": len(y_te), "uncertainty_p75_pct": uncertainty_pct, **results},
        "features": ["state", "season", "crop", "log_area_ha", "state_temp_c", "state_humidity_pct", "state_annual_rain_mm", "historical_crop_mean", "historical_district_crop_mean"],
        "known_limitations": "District-level Indian government statistics reflect macro historical yields (1997-2015) and exclude farm-specific hybrid seed variety or unexpected hail/pest shocks; predictions include an explicit uncertainty band.",
        "artifact_path": "trained_models/crop_yield/yield_model.joblib",
    }


def train_price_and_demand() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    print("\n=== [4/7] Training Market Price & Demand Forecasting (Chronological Holdout >=2017) ===")
    base = PROC_DIR / "market_prices"
    tr = load_csv_rows(base / "train.csv")
    te = load_csv_rows(base / "test.csv")

    crops = sorted({r["crop"] for r in tr})
    states = sorted({r["state"] for r in tr})
    crop_map = {c: i + 1 for i, c in enumerate(crops)}
    state_map = {s: i + 1 for i, s in enumerate(states)}

    def to_xy(rows):
        X, y_price, y_dem = [], [], []
        for r in rows:
            month = int(r["month"])
            lag1 = float(r["lag_1_modal"])
            lag3 = float(r["lag_3_modal"])
            lag7 = float(r["lag_7_modal"])
            roll7 = float(r["rolling_7_mean"])
            arr = float(r["arrivals_tonnes"])
            target = float(r["target_modal_price"])
            X.append([
                float(crop_map.get(r["crop"], 0)),
                float(state_map.get(r["state"], 0)),
                float(np.sin(2 * np.pi * month / 12.0)),
                float(np.cos(2 * np.pi * month / 12.0)),
                lag1,
                lag3,
                lag7,
                roll7,
                float(np.log1p(max(0.0, arr))),
                lag1 - lag7,
            ])
            y_price.append(target)
            # Demand regime label: 2=High (price rising >2% vs 7d mean), 1=Moderate, 0=Low (price dipping <-2%)
            pct_diff = (target - roll7) / max(roll7, 1.0)
            y_dem.append(2 if pct_diff > 0.02 else (0 if pct_diff < -0.02 else 1))
        return np.array(X, dtype=np.float32), np.array(y_price, dtype=np.float32), np.array(y_dem, dtype=np.int64)

    X_tr, y_tr, yd_tr = to_xy(tr)
    X_te, y_te, yd_te = to_xy(te)

    # Sample up to 250k train rows for fast reproducible training if huge
    if len(X_tr) > 250000:
        rng = np.random.default_rng(42)
        idx = rng.choice(len(X_tr), size=250000, replace=False)
        X_tr_fit, y_tr_fit, yd_tr_fit = X_tr[idx], y_tr[idx], yd_tr[idx]
    else:
        X_tr_fit, y_tr_fit, yd_tr_fit = X_tr, y_tr, yd_tr

    candidates = {
        "XGBoostRegressor": xgb.XGBRegressor(n_estimators=160, max_depth=6, learning_rate=0.07, subsample=0.85, random_state=42),
        "RandomForestRegressor": xgb.XGBRFRegressor(n_estimators=120, max_depth=8, random_state=42),
        "RidgeRegressor": NumpyRidgeRegressor(alpha=1.0),
    }

    results = {}
    best_name, best_rmse, best_model = None, 1e18, None
    for name, reg in candidates.items():
        reg.fit(X_tr_fit, y_tr_fit)
        preds = np.clip(reg.predict(X_te), 100.0, None)
        m = compute_regression_metrics(y_te, preds)
        results[name] = m
        print(f"  Price {name}: RMSE={m['rmse']} MAE={m['mae']} MAPE={m['mape_pct']}% R2={m['r2']}")
        if m["rmse"] < best_rmse:
            best_rmse = m["rmse"]
            best_name = name
            best_model = reg

    out_p = MODELS_DIR / "price_forecasting"
    out_p.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": best_model, "model_name": best_name, "crop_map": crop_map, "state_map": state_map}, out_p / "price_model.joblib")
    (out_p / "metrics.json").write_text(json.dumps({"best_model": best_name, "comparison": results}, indent=2), encoding="utf-8")

    # Demand forecasting classifier
    dem_clf = xgb.XGBClassifier(n_estimators=120, max_depth=5, learning_rate=0.08, random_state=42, eval_metric="mlogloss")
    dem_clf.fit(X_tr_fit, yd_tr_fit)
    dem_preds = dem_clf.predict(X_te)
    dem_metrics = compute_classification_metrics(yd_te, dem_preds, 3)
    print(f"  Demand Classifier XGBoost: acc={dem_metrics['accuracy']} f1={dem_metrics['f1_macro']}")

    out_d = MODELS_DIR / "demand_forecasting"
    out_d.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": dem_clf, "classes": ["Low", "Moderate", "High"], "crop_map": crop_map, "state_map": state_map}, out_d / "demand_model.joblib")
    (out_d / "metrics.json").write_text(json.dumps(dem_metrics, indent=2), encoding="utf-8")

    p_meta = {
        "model_name": f"Mandi Price Forecasting ({best_name})",
        "model_version": "1.0.0",
        "dataset_version": "1.0.0",
        "training_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "evaluation_metrics": {"best_model": best_name, "test_samples": len(y_te), **results},
        "features": ["crop", "state", "month_sin", "month_cos", "lag_1_modal", "lag_3_modal", "lag_7_modal", "rolling_7_mean", "log_arrivals", "momentum_7d"],
        "known_limitations": "Trained on historical AGMARKNET archives (2014-2017); live API mandi anomalies, sudden export bans, or extreme weather shocks require combining with live market feeds.",
        "artifact_path": "trained_models/price_forecasting/price_model.joblib",
    }
    d_meta = {
        "model_name": "Market Demand Regime Classifier (XGBoost)",
        "model_version": "1.0.0",
        "dataset_version": "1.0.0",
        "training_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "evaluation_metrics": {"test_samples": len(yd_te), **{k: v for k, v in dem_metrics.items() if k != "confusion_matrix"}},
        "features": ["crop", "state", "month_sin", "month_cos", "lag_1_modal", "lag_3_modal", "lag_7_modal", "rolling_7_mean", "log_arrivals", "momentum_7d"],
        "known_limitations": "Demand regime is proxied from arrival-price momentum relative to 7-day rolling modal mean.",
        "artifact_path": "trained_models/demand_forecasting/demand_model.joblib",
    }
    return p_meta, d_meta


def train_irrigation_model() -> Dict[str, Any]:
    print("\n=== [5/7] Training Irrigation ET0 / Water Deficit Regressor ===")
    base = PROC_DIR / "irrigation"
    tr = load_csv_rows(base / "train.csv")
    te = load_csv_rows(base / "test.csv")

    def to_xy(rows):
        X, y = [], []
        for r in rows:
            m = int(r["month"])
            X.append([
                float(np.sin(2 * np.pi * m / 12.0)),
                float(np.cos(2 * np.pi * m / 12.0)),
                float(r["temp_mean_c"]),
                float(r["precipitation_mm"]),
                float(r["wind_max_kmh"]),
            ])
            y.append(float(r["et0_fao_mm"]))
        return np.array(X, dtype=np.float32), np.array(y, dtype=np.float32)

    X_tr, y_tr = to_xy(tr)
    X_te, y_te = to_xy(te)

    reg = xgb.XGBRegressor(n_estimators=120, max_depth=4, learning_rate=0.07, random_state=42)
    reg.fit(X_tr, y_tr)
    preds = np.clip(reg.predict(X_te), 0.1, None)
    metrics = compute_regression_metrics(y_te, preds)
    print(f"  ET0 Regressor: RMSE={metrics['rmse']} MAE={metrics['mae']} R2={metrics['r2']}")

    out_dir = MODELS_DIR / "irrigation"
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": reg}, out_dir / "irrigation_model.joblib")
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    return {
        "model_name": "FAO-ET0 Water Demand Surrogate (XGBoost)",
        "model_version": "1.0.0",
        "dataset_version": "1.0.0",
        "training_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "evaluation_metrics": {"test_samples": len(y_te), **metrics},
        "features": ["month_sin", "month_cos", "temp_mean_c", "precipitation_mm", "wind_max_kmh"],
        "known_limitations": "Evaluated on Nov-Dec out-of-time 2024 Open-Meteo archive; paired with FAO-56 Kc stage coefficients and physical sensor overrides when connected.",
        "artifact_path": "trained_models/irrigation/irrigation_model.joblib",
    }


class ImageFolderListDataset(Dataset):
    def __init__(self, samples: List[Tuple[Path, int]], transform) -> None:
        self.samples = samples
        self.transform = transform

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int):
        path, label = self.samples[idx]
        with Image.open(path) as im:
            img = im.convert("RGB")
        return self.transform(img), label


def train_torch_vision_model(
    data_dir: Path,
    out_dir: Path,
    model_filename: str,
    title: str,
    epochs: int = 8,
) -> Dict[str, Any]:
    torch.manual_seed(42)
    train_root = data_dir / "train"
    test_root = data_dir / "test"

    classes = sorted([d.name for d in train_root.iterdir() if d.is_dir()])
    cls_to_idx = {c: i for i, c in enumerate(classes)}

    def collect(split_root: Path) -> List[Tuple[Path, int]]:
        items = []
        for c in classes:
            cdir = split_root / c
            if not cdir.exists():
                continue
            for p in sorted(cdir.iterdir()):
                if p.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                    items.append((p, cls_to_idx[c]))
        return items

    tr_samples = collect(train_root)
    te_samples = collect(test_root)

    tr_tf = transforms.Compose([
        transforms.Resize((160, 160)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomRotation(12),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    te_tf = transforms.Compose([
        transforms.Resize((160, 160)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])

    tr_loader = DataLoader(ImageFolderListDataset(tr_samples, tr_tf), batch_size=24, shuffle=True)
    te_loader = DataLoader(ImageFolderListDataset(te_samples, te_tf), batch_size=24, shuffle=False)

    try:
        backbone = models.mobilenet_v2(weights=models.MobileNet_V2_Weights.DEFAULT)
        pretrained_used = True
    except Exception:
        backbone = models.mobilenet_v2(weights=None)
        pretrained_used = False

    # Freeze early feature blocks and fine-tune last 4 inverted residual blocks + classifier
    for idx_b, block in enumerate(backbone.features):
        req_grad = idx_b >= 14 or not pretrained_used
        for p in block.parameters():
            p.requires_grad = req_grad

    in_features = backbone.classifier[1].in_features
    backbone.classifier = nn.Sequential(
        nn.Dropout(0.25),
        nn.Linear(in_features, len(classes)),
    )

    device = torch.device("cpu")
    backbone.to(device)
    optimizer = torch.optim.AdamW(filter(lambda p: p.requires_grad, backbone.parameters()), lr=7e-4, weight_decay=1e-4)
    criterion = nn.CrossEntropyLoss()

    for ep in range(epochs):
        backbone.train()
        total_loss = 0.0
        for xb, yb in tr_loader:
            optimizer.zero_grad()
            out = backbone(xb.to(device))
            loss = criterion(out, yb.to(device))
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item()) * len(yb)
        print(f"  [{title}] Epoch {ep + 1}/{epochs} train_loss={total_loss / max(1, len(tr_samples)):.4f}")

    backbone.eval()
    y_true, y_pred = [], []
    with torch.no_grad():
        for xb, yb in te_loader:
            logits = backbone(xb.to(device))
            preds = torch.argmax(logits, dim=1).cpu().numpy().tolist()
            y_pred.extend(preds)
            y_true.extend(yb.numpy().tolist())

    metrics = compute_classification_metrics(np.array(y_true), np.array(y_pred), len(classes))
    print(f"  [{title}] Test Accuracy={metrics['accuracy']} F1={metrics['f1_macro']} (n_test={len(y_true)})")

    out_dir.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state_dict": backbone.state_dict(),
            "classes": classes,
            "img_size": 160,
            "pretrained_backbone": pretrained_used,
            "architecture": "mobilenet_v2",
        },
        out_dir / model_filename,
    )
    (out_dir / "metrics.json").write_text(json.dumps({"classes": classes, "train_images": len(tr_samples), "test_images": len(te_samples), "pretrained_backbone": pretrained_used, **metrics}, indent=2), encoding="utf-8")

    return {
        "metrics": metrics,
        "classes": classes,
        "train_images": len(tr_samples),
        "test_images": len(te_samples),
        "pretrained_backbone": pretrained_used,
    }


def main() -> None:
    registry: List[Dict[str, Any]] = []
    registry.append(train_crop_recommendation())
    registry.append(train_fertilizer_recommendation())
    registry.append(train_crop_yield())
    p_meta, d_meta = train_price_and_demand()
    registry.extend([p_meta, d_meta])
    registry.append(train_irrigation_model())

    print("\n=== [6/7] Training PlantDoc Leaf Disease CNN (MobileNetV2 + Grad-CAM) ===")
    dis_res = train_torch_vision_model(
        data_dir=RAW_DIR / "plant_disease" / "PlantDoc",
        out_dir=MODELS_DIR / "disease_detection",
        model_filename="disease_cnn.pt",
        title="PlantDoc Disease CNN",
        epochs=6,
    )
    registry.append({
        "model_name": "Plant Disease Classifier (MobileNetV2 + Grad-CAM)",
        "model_version": "1.0.0",
        "dataset_version": "1.0.0",
        "training_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "evaluation_metrics": {"test_samples": dis_res["test_images"], "train_samples": dis_res["train_images"], **{k: v for k, v in dis_res["metrics"].items() if k != "confusion_matrix"}},
        "features": ["RGB Field Leaf Image (160x160)"],
        "known_limitations": "Trained on the 10-class PlantDoc real-field leaf sample (pass --full to download_datasets.py for all 28 classes). PlantDoc lacks pixel-level severity masks, so Grad-CAM heatmaps show indicative model attention areas rather than calibrated severity measurements.",
        "artifact_path": "trained_models/disease_detection/disease_cnn.pt",
    })

    print("\n=== [7/7] Training Agricultural Pest CNN (MobileNetV2) ===")
    pest_res = train_torch_vision_model(
        data_dir=RAW_DIR / "pest_detection" / "Pests_Classification",
        out_dir=MODELS_DIR / "pest_detection",
        model_filename="pest_cnn.pt",
        title="Pest Detection CNN",
        epochs=8,
    )
    registry.append({
        "model_name": "Agricultural Pest Classifier (MobileNetV2)",
        "model_version": "1.0.0",
        "dataset_version": "1.0.0",
        "training_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "evaluation_metrics": {"test_samples": pest_res["test_images"], "train_samples": pest_res["train_images"], **{k: v for k, v in pest_res["metrics"].items() if k != "confusion_matrix"}},
        "features": ["RGB Pest Image (160x160)"],
        "known_limitations": "Trained on 12 agricultural pest classes (240 images). For broader 102-class production deployment, download the full IP102 dataset per DATASET_GUIDE.md.",
        "artifact_path": "trained_models/pest_detection/pest_cnn.pt",
    })

    reg_path = MODELS_DIR / "model_registry.json"
    reg_path.write_text(json.dumps(registry, indent=2), encoding="utf-8")
    print(f"\nAll 8 models trained and saved! Model registry written to {reg_path}")


if __name__ == "__main__":
    main()
