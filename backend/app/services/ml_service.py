"""
AgroMind AI — ML & Deep Learning Inference Service
Loads saved models from trained_models/, runs real inference, generates Grad-CAM
visual explanations for leaf disease images, and provides model metadata.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import joblib
import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms

from app.core.config import settings

CROP_KNOWLEDGE: Dict[str, Dict[str, Any]] = {
    "rice": {"duration_days": 125, "water_mm": 1200, "yield_qtl_acre": 22.0, "cost_acre": 22000, "price_qtl": 2350, "seasons": ["kharif"]},
    "maize": {"duration_days": 100, "water_mm": 500, "yield_qtl_acre": 20.0, "cost_acre": 16500, "price_qtl": 2225, "seasons": ["kharif", "rabi"]},
    "chickpea": {"duration_days": 110, "water_mm": 350, "yield_qtl_acre": 7.5, "cost_acre": 14000, "price_qtl": 5450, "seasons": ["rabi"]},
    "kidneybeans": {"duration_days": 95, "water_mm": 420, "yield_qtl_acre": 6.5, "cost_acre": 16000, "price_qtl": 7200, "seasons": ["kharif"]},
    "pigeonpeas": {"duration_days": 160, "water_mm": 450, "yield_qtl_acre": 6.8, "cost_acre": 15000, "price_qtl": 7550, "seasons": ["kharif"]},
    "mothbeans": {"duration_days": 75, "water_mm": 280, "yield_qtl_acre": 4.2, "cost_acre": 10500, "price_qtl": 6800, "seasons": ["kharif"]},
    "mungbean": {"duration_days": 70, "water_mm": 320, "yield_qtl_acre": 4.8, "cost_acre": 12000, "price_qtl": 8680, "seasons": ["kharif", "zaid"]},
    "blackgram": {"duration_days": 85, "water_mm": 360, "yield_qtl_acre": 5.0, "cost_acre": 13000, "price_qtl": 7400, "seasons": ["kharif", "rabi"]},
    "lentil": {"duration_days": 115, "water_mm": 320, "yield_qtl_acre": 5.8, "cost_acre": 13500, "price_qtl": 6700, "seasons": ["rabi"]},
    "pomegranate": {"duration_days": 180, "water_mm": 650, "yield_qtl_acre": 42.0, "cost_acre": 58000, "price_qtl": 8500, "seasons": ["perennial"]},
    "banana": {"duration_days": 330, "water_mm": 1600, "yield_qtl_acre": 180.0, "cost_acre": 55000, "price_qtl": 1850, "seasons": ["perennial", "kharif"]},
    "mango": {"duration_days": 365, "water_mm": 900, "yield_qtl_acre": 38.0, "cost_acre": 35000, "price_qtl": 4200, "seasons": ["perennial"]},
    "grapes": {"duration_days": 140, "water_mm": 750, "yield_qtl_acre": 85.0, "cost_acre": 75000, "price_qtl": 5500, "seasons": ["perennial", "rabi"]},
    "watermelon": {"duration_days": 85, "water_mm": 420, "yield_qtl_acre": 95.0, "cost_acre": 21000, "price_qtl": 1400, "seasons": ["zaid"]},
    "muskmelon": {"duration_days": 80, "water_mm": 380, "yield_qtl_acre": 68.0, "cost_acre": 20000, "price_qtl": 1800, "seasons": ["zaid"]},
    "apple": {"duration_days": 240, "water_mm": 900, "yield_qtl_acre": 45.0, "cost_acre": 65000, "price_qtl": 7800, "seasons": ["rabi", "perennial"]},
    "orange": {"duration_days": 240, "water_mm": 850, "yield_qtl_acre": 48.0, "cost_acre": 38000, "price_qtl": 3600, "seasons": ["perennial"]},
    "papaya": {"duration_days": 280, "water_mm": 1100, "yield_qtl_acre": 160.0, "cost_acre": 42000, "price_qtl": 1700, "seasons": ["perennial"]},
    "coconut": {"duration_days": 365, "water_mm": 1400, "yield_qtl_acre": 55.0, "cost_acre": 32000, "price_qtl": 3100, "seasons": ["perennial"]},
    "cotton": {"duration_days": 165, "water_mm": 700, "yield_qtl_acre": 9.5, "cost_acre": 25000, "price_qtl": 7120, "seasons": ["kharif"]},
    "jute": {"duration_days": 120, "water_mm": 1100, "yield_qtl_acre": 11.0, "cost_acre": 19500, "price_qtl": 5335, "seasons": ["kharif"]},
    "coffee": {"duration_days": 270, "water_mm": 1500, "yield_qtl_acre": 4.5, "cost_acre": 45000, "price_qtl": 18500, "seasons": ["perennial"]},
    "groundnut": {"duration_days": 110, "water_mm": 450, "yield_qtl_acre": 9.0, "cost_acre": 18500, "price_qtl": 6780, "seasons": ["kharif", "rabi"]},
}

DISEASE_GUIDANCE: Dict[str, Dict[str, Any]] = {
    "early blight": {
        "symptoms": ["Concentric brown bullseye rings on older lower leaves", "Yellowing halo around necrotic spots"],
        "preventive": ["Prune infected lower foliage", "Ensure 3-year non-solanaceous crop rotation", "Apply copper oxychloride or Mancozeb as per ICAR guidelines"],
    },
    "late blight": {
        "symptoms": ["Water-soaked dark green to purplish-black lesions", "White fungal sporulation on leaf underside during high humidity"],
        "preventive": ["Avoid overhead evening irrigation", "Improve canopy airflow", "Consult local KVK/agri-expert immediately for protective fungicide spray"],
    },
    "mold": {
        "symptoms": ["Pale yellow spots on upper leaf surface", "Olive-green velvety fungal growth underneath"],
        "preventive": ["Reduce greenhouse/canopy humidity", "Increase plant spacing and remove infected leaves"],
    },
    "septoria": {
        "symptoms": ["Small circular gray-centered spots with dark borders", "Premature yellowing and defoliation"],
        "preventive": ["Mulch soil base to stop rain splash", "Sanitize tools and avoid working wet foliage"],
    },
    "rust": {
        "symptoms": ["Cinnamon-brown or orange powdery pustules on leaf blades"],
        "preventive": ["Select rust-tolerant hybrids", "Remove volunteer hosts and monitor humidity"],
    },
    "scab": {
        "symptoms": ["Olive-brown velvety lesions turning corky on leaves and fruits"],
        "preventive": ["Clear fallen leaf litter in autumn/winter", "Prune canopy for sunlight penetration"],
    },
    "healthy": {
        "symptoms": ["No significant disease lesions detected on the leaf lamina"],
        "preventive": ["Continue regular scouting every 5-7 days", "Maintain balanced NPK and irrigation schedule"],
    },
}

PEST_GUIDANCE: Dict[str, Dict[str, Any]] = {
    "aphid": {"risk": "High", "crops": ["Mustard", "Cotton", "Tomato", "Chilli"], "advice": "Sap-sucking pest transmitting viral mosaic. Encourage ladybird predators; use neem oil (Azadirachtin 1500 ppm) at early infestation."},
    "caterpillar": {"risk": "High", "crops": ["Maize", "Cotton", "Chickpea", "Tomato"], "advice": "Defoliator/borer feeding on leaves and pods. Install pheromone traps (5/acre) and inspect egg masses."},
    "cutworm": {"risk": "Medium", "crops": ["Potato", "Maize", "Onion"], "advice": "Cuts young seedlings at soil collar overnight. Deep summer ploughing and field bund sanitation help reduce larvae."},
    "earheadbug": {"risk": "Medium", "crops": ["Rice", "Sorghum", "Millet"], "advice": "Sucks milky sap during panicle grain-filling causing chaffy grains. Keep bunds weed-free."},
    "leafhopper": {"risk": "Medium", "crops": ["Rice", "Cotton", "Okra"], "advice": "Causes hopper-burn yellowing and transmits viral diseases. Use yellow sticky traps and avoid excess nitrogen."},
    "locust": {"risk": "Critical", "crops": ["All standing crops"], "advice": "Migratory swarming pest. Report sightings immediately to district agriculture helpline and verify community alerts."},
    "mites": {"risk": "Medium", "crops": ["Chilli", "Cotton", "Tomato"], "advice": "Leaf curling and bronzing on undersides. Avoid dusty field edges and consult expert before acaricide use."},
    "stemborer": {"risk": "High", "crops": ["Rice", "Maize", "Sugarcane"], "advice": "Causes 'dead-heart' in vegetative stage and 'white-ear' at flowering. Release Trichogramma egg parasitoids."},
    "thrips": {"risk": "Medium", "crops": ["Onion", "Chilli", "Cotton"], "advice": "Silvery streaks and upward leaf curl. Use blue sticky traps and overhead sprinkler disruption where appropriate."},
    "weevil": {"risk": "Medium", "crops": ["Stored grains", "Sweet potato", "Banana"], "advice": "Inspect storage sacks and field crowns; maintain clean dry storage below 12% moisture."},
    "whitefly": {"risk": "High", "crops": ["Cotton", "Tomato", "Soyabean"], "advice": "Vector for leaf curl virus and honeydew sooty mold. Deploy yellow sticky traps and avoid broad-spectrum pyrethroids."},
    "slaters": {"risk": "Low", "crops": ["Nursery seedlings"], "advice": "Feed on decaying mulch and tender seedlings; clear excess wet plant debris around nurseries."},
}


class MLService:
    def __init__(self) -> None:
        self._crop_bundle = None
        self._fert_bundle = None
        self._yield_bundle = None
        self._price_bundle = None
        self._demand_bundle = None
        self._irrig_bundle = None
        self._disease_model = None
        self._pest_model = None

    def _load_crop(self):
        if self._crop_bundle is None:
            self._crop_bundle = joblib.load(settings.MODELS_DIR / "crop_recommendation" / "crop_model.joblib")
        return self._crop_bundle

    def _load_fert(self):
        if self._fert_bundle is None:
            self._fert_bundle = joblib.load(settings.MODELS_DIR / "fertilizer_recommendation" / "fertilizer_model.joblib")
        return self._fert_bundle

    def _load_yield(self):
        if self._yield_bundle is None:
            self._yield_bundle = joblib.load(settings.MODELS_DIR / "crop_yield" / "yield_model.joblib")
        return self._yield_bundle

    def _load_price(self):
        if self._price_bundle is None:
            self._price_bundle = joblib.load(settings.MODELS_DIR / "price_forecasting" / "price_model.joblib")
        return self._price_bundle

    def _load_demand(self):
        if self._demand_bundle is None:
            self._demand_bundle = joblib.load(settings.MODELS_DIR / "demand_forecasting" / "demand_model.joblib")
        return self._demand_bundle

    def _load_irrigation(self):
        if self._irrig_bundle is None:
            self._irrig_bundle = joblib.load(settings.MODELS_DIR / "irrigation" / "irrigation_model.joblib")
        return self._irrig_bundle

    def _load_vision_model(self, pt_path: Path):
        ckpt = torch.load(pt_path, map_location="cpu", weights_only=False)
        classes = ckpt["classes"]
        backbone = models.mobilenet_v2(weights=None)
        in_features = backbone.classifier[1].in_features
        backbone.classifier = nn.Sequential(nn.Dropout(0.25), nn.Linear(in_features, len(classes)))
        backbone.load_state_dict(ckpt["state_dict"])
        backbone.eval()
        return {"model": backbone, "classes": classes, "img_size": ckpt.get("img_size", 160)}

    def recommend_crops(
        self,
        n: float,
        p: float,
        k: float,
        temperature: float,
        humidity: float,
        ph: float,
        rainfall: float,
        area_acres: float = 2.0,
        water_availability: str = "medium",
        season: str = "kharif",
        soil_type: str = "Red Loam",
    ) -> Dict[str, Any]:
        bundle = self._load_crop()
        model = bundle["model"]
        classes: List[str] = bundle["classes"]
        X = np.array([[n, p, k, temperature, humidity, ph, rainfall]], dtype=np.float32)
        probs = model.predict_proba(X)[0]

        water_budget_mm = {"low": 450, "medium": 800, "high": 1600}.get(water_availability.lower(), 800)
        season_norm = season.lower().strip()

        scored = []
        for idx, cls in enumerate(classes):
            ml_conf = float(probs[idx])
            meta = CROP_KNOWLEDGE.get(cls, {"duration_days": 110, "water_mm": 600, "yield_qtl_acre": 12.0, "cost_acre": 18000, "price_qtl": 3500, "seasons": ["kharif", "rabi"]})
            water_fit = 1.0 if meta["water_mm"] <= water_budget_mm else max(0.35, water_budget_mm / meta["water_mm"])
            season_fit = 1.0 if (season_norm in meta["seasons"] or "perennial" in meta["seasons"]) else 0.65
            # Multi-factor suitability blends trained ML probability with water & season constraints
            suitability = round((0.68 * ml_conf + 0.18 * water_fit + 0.14 * season_fit) * 100.0, 1)

            exp_yield_qtl = round(meta["yield_qtl_acre"] * area_acres, 2)
            cult_cost = round(meta["cost_acre"] * area_acres, 2)
            pot_rev = round(exp_yield_qtl * meta["price_qtl"], 2)
            est_profit = round(pot_rev - cult_cost, 2)

            reasons = [
                f"ML soil/climate compatibility confidence: {round(ml_conf * 100, 1)}% (N={n}, P={p}, K={k}, pH={ph}, rain={rainfall}mm)",
                f"Water demand ({meta['water_mm']} mm) fits '{water_availability}' irrigation profile" if water_fit >= 0.9 else f"Moderate water deficit risk for '{water_availability}' supply ({meta['water_mm']} mm needed)",
                f"Season alignment ({season_norm.title()}): {round(season_fit * 100)}% fit for {soil_type} soil",
            ]
            scored.append({
                "crop": cls.title(),
                "suitability_score": suitability,
                "model_confidence_pct": round(ml_conf * 100, 1),
                "soil_compatibility": "High" if ml_conf > 0.2 else ("Moderate" if ml_conf > 0.05 else "Low"),
                "crop_duration_days": meta["duration_days"],
                "water_requirement_mm": meta["water_mm"],
                "expected_yield_quintals": exp_yield_qtl,
                "cultivation_cost_inr": cult_cost,
                "potential_revenue_inr": pot_rev,
                "estimated_profit_inr": est_profit,
                "reasons": reasons,
                "disclaimer": "Financial estimates use ICAR/MSP benchmarks and are NOT guaranteed.",
            })

        # Rank primarily by suitability score (incorporating ML confidence + water + season)
        scored.sort(key=lambda x: (x["model_confidence_pct"], x["suitability_score"]), reverse=True)
        metrics_file = settings.MODELS_DIR / "crop_recommendation" / "metrics.json"
        comparison = json.loads(metrics_file.read_text(encoding="utf-8")).get("comparison", {}) if metrics_file.exists() else {}

        return {
            "data_source_type": "Model Prediction",
            "model_name": bundle["model_name"],
            "model_version": bundle.get("model_version", "1.1.0"),
            "top_recommendations": scored[:5],
            "model_comparison_metrics": comparison,
        }

    def recommend_fertilizer(
        self,
        temperature: float,
        humidity: float,
        moisture: float,
        soil_type: str,
        crop_type: str,
        nitrogen: float,
        phosphorus: float,
        potassium: float,
        ph: float = 6.5,
    ) -> Dict[str, Any]:
        bundle = self._load_fert()
        model = bundle["model"]
        soil_map = bundle["soil_map"]
        crop_map = bundle["crop_map"]
        classes = bundle["classes"]

        s_idx = soil_map.get(soil_type, 0)
        c_idx = crop_map.get(crop_type, 0)
        X = np.array([[temperature, humidity, moisture, s_idx, c_idx, nitrogen, potassium, phosphorus]], dtype=np.float32)
        probs = model.predict_proba(X)[0]
        top_idx = int(np.argmax(probs))
        rec_fert = classes[top_idx]

        deficiencies = []
        if nitrogen < 240:
            deficiencies.append("Low Nitrogen (N) — vegetative vigor & chlorophyll support needed")
        if phosphorus < 22:
            deficiencies.append("Low Phosphorus (P) — root establishment & flowering support needed")
        if potassium < 140:
            deficiencies.append("Low Potassium (K) — drought tolerance & grain quality support needed")
        if ph < 5.5:
            deficiencies.append(f"Acidic Soil (pH {ph}) — agricultural lime amendment recommended before basal fertilization")
        elif ph > 8.2:
            deficiencies.append(f"Alkaline Soil (pH {ph}) — gypsum + organic compost recommended to unlock micronutrients")
        if not deficiencies:
            deficiencies.append("Macronutrients within moderate agronomic range; apply split maintenance doses")

        return {
            "data_source_type": "Model Prediction",
            "model_name": bundle["model_name"],
            "model_version": bundle.get("model_version", "1.1.0"),
            "recommended_fertilizer": rec_fert,
            "confidence_pct": round(float(probs[top_idx]) * 100.0, 1),
            "deficiencies": deficiencies,
            "organic_alternatives": [
                "FYM (Farmyard Manure) @ 4-5 tonnes/acre or Vermicompost @ 1.5-2 tonnes/acre",
                "Neem-coated compost & Rhizobium/Azotobacter biofertilizer seed treatment",
                "Green manuring (Dhaincha/Sunhemp) before Kharif transplanting",
            ],
            "application_timing": "Apply Phosphorus & Potassium as basal dose at sowing; split Nitrogen into 2-3 doses (basal, active vegetative, pre-flowering) avoiding heavy rainfall days.",
            "precautions": "Verify final kg/acre dosage against your district Krishi Vigyan Kendra (KVK) Soil Health Card guidelines. Never apply urea onto waterlogged soil or immediately before heavy rain.",
        }

    def predict_yield(
        self,
        state: str,
        district: str,
        season: str,
        crop: str,
        area_acres: float,
        temp_c: float,
        humidity_pct: float,
        annual_rain_mm: float,
    ) -> Dict[str, Any]:
        bundle = self._load_yield()
        area_ha = area_acres * 0.404686
        c_key = crop.strip().title()
        s_key = state.strip().title()
        seas_key = season.strip().title()
        d_key = district.strip().upper()

        c_mean = bundle["crop_mean_map"].get(c_key, bundle["global_mean"])
        dc_mean = bundle["dist_crop_mean_map"].get(f"{d_key}|{c_key}", c_mean)

        X = np.array([[
            float(bundle["state_map"].get(s_key, 0)),
            float(bundle["season_map"].get(seas_key, 0)),
            float(bundle["crop_map"].get(c_key, 0)),
            float(np.log1p(area_ha)),
            temp_c,
            humidity_pct,
            annual_rain_mm,
            c_mean,
            dc_mean,
        ]], dtype=np.float32)

        pred_t_ha = float(np.clip(bundle["model"].predict(X)[0], 0.1, 100.0))
        # Convert tonnes/hectare -> quintals/acre (1 tonne = 10 qtl, 1 acre = 0.404686 ha)
        pred_qtl_per_acre = round(pred_t_ha * 10.0 * 0.404686, 2)
        total_qtl = round(pred_qtl_per_acre * area_acres, 2)
        unc = bundle.get("uncertainty_pct", 24.0)

        metrics_path = settings.MODELS_DIR / "crop_yield" / "metrics.json"
        comp = json.loads(metrics_path.read_text(encoding="utf-8")).get("comparison", {}) if metrics_path.exists() else {}

        return {
            "data_source_type": "Model Prediction",
            "model_name": bundle["model_name"],
            "model_version": bundle.get("model_version", "1.1.0"),
            "crop": c_key,
            "area_acres": area_acres,
            "estimated_yield_quintal_per_acre": pred_qtl_per_acre,
            "total_estimated_production_quintals": total_qtl,
            "historical_district_baseline_t_ha": round(dc_mean, 2),
            "prediction_uncertainty_pct": unc,
            "confidence_range_quintals": [
                round(total_qtl * max(0.3, 1.0 - unc / 100.0), 2),
                round(total_qtl * (1.0 + unc / 100.0), 2),
            ],
            "model_comparison_metrics": comp,
            "disclaimer": "Yield predictions carry natural weather/pest variance and are never guaranteed.",
        }

    def forecast_market_price(
        self,
        crop: str,
        state: str,
        recent_prices: List[float],
        arrivals_tonnes: Optional[float] = None,
        horizon_days: int = 7,
        month: int = 12,
    ) -> Dict[str, Any]:
        if len(recent_prices) < 7:
            raise ValueError("At least seven real historical price observations are required for a forecast.")
        if arrivals_tonnes is None:
            raise ValueError("A real mandi arrivals observation is required for a forecast.")
        p_bundle = self._load_price()
        d_bundle = self._load_demand()
        lag1 = recent_prices[-1]
        lag3 = recent_prices[-3]
        lag7 = recent_prices[-7]
        roll7 = float(np.mean(recent_prices[-7:]))

        c_idx = float(p_bundle["crop_map"].get(crop, 0))
        s_idx = float(p_bundle["state_map"].get(state, 0))

        preds = []
        cur_hist = list(recent_prices)
        for step in range(1, horizon_days + 1):
            l1 = cur_hist[-1]
            l3 = cur_hist[-3] if len(cur_hist) >= 3 else l1
            l7 = cur_hist[-7] if len(cur_hist) >= 7 else l1
            r7 = float(np.mean(cur_hist[-7:]))
            X = np.array([[
                c_idx, s_idx,
                float(np.sin(2 * np.pi * month / 12.0)),
                float(np.cos(2 * np.pi * month / 12.0)),
                l1, l3, l7, r7,
                float(np.log1p(max(0.0, arrivals_tonnes))),
                l1 - l7,
            ]], dtype=np.float32)
            nxt = float(np.clip(p_bundle["model"].predict(X)[0], 200.0, 45000.0))
            preds.append({"day_ahead": step, "predicted_modal_price_quintal": round(nxt, 2)})
            cur_hist.append(nxt)

        X_last = np.array([[
            c_idx, s_idx,
            float(np.sin(2 * np.pi * month / 12.0)),
            float(np.cos(2 * np.pi * month / 12.0)),
            lag1, lag3, lag7, roll7,
            float(np.log1p(max(0.0, arrivals_tonnes))),
            lag1 - lag7,
        ]], dtype=np.float32)
        d_probs = d_bundle["model"].predict_proba(X_last)[0]
        d_cls = d_bundle["classes"][int(np.argmax(d_probs))]

        return {
            "data_source_type": "Model Prediction",
            "model_name": p_bundle["model_name"],
            "model_version": p_bundle.get("model_version", "1.1.0"),
            "horizon_days": horizon_days,
            "demand_indicator": d_cls,
            "demand_confidence_pct": round(float(np.max(d_probs)) * 100.0, 1),
            "forecast_series": preds,
            "disclaimer": "Forecasts are modelled from historical AGMARKNET price-arrival patterns and do not guarantee future mandi clearing prices.",
        }

    def estimate_et0_mm(self, month: int, temp_mean_c: float, rain_mm: float, wind_kmh: float) -> float:
        bundle = self._load_irrigation()
        X = np.array([[
            float(np.sin(2 * np.pi * month / 12.0)),
            float(np.cos(2 * np.pi * month / 12.0)),
            temp_mean_c,
            rain_mm,
            wind_kmh,
        ]], dtype=np.float32)
        return round(float(np.clip(bundle["model"].predict(X)[0], 1.2, 9.5)), 2)

    def predict_disease_with_gradcam(self, image_path: Path) -> Dict[str, Any]:
        if self._disease_model is None:
            self._disease_model = self._load_vision_model(settings.MODELS_DIR / "disease_detection" / "disease_cnn.pt")

        model = self._disease_model["model"]
        classes: List[str] = self._disease_model["classes"]
        img_size: int = self._disease_model["img_size"]

        tf = transforms.Compose([
            transforms.Resize((img_size, img_size)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])
        with Image.open(image_path) as im:
            rgb = im.convert("RGB")
            tensor = tf(rgb).unsqueeze(0)
            orig_bgr = cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2BGR)

        # Hook last conv layer in MobileNetV2 features for real Grad-CAM
        activations, gradients = [], []
        target_layer = model.features[-1]
        h_fwd = target_layer.register_forward_hook(lambda _m, _i, out: activations.append(out.detach()))
        h_bwd = target_layer.register_full_backward_hook(lambda _m, _gi, go: gradients.append(go[0].detach()))

        try:
            model.zero_grad()
            logits = model(tensor)
            probs = torch.softmax(logits, dim=1)[0]
            pred_idx = int(torch.argmax(probs).item())
            logits[0, pred_idx].backward()

            act = activations[0][0]  # C x H x W
            grad = gradients[0][0]   # C x H x W
            weights = torch.mean(grad, dim=(1, 2))
            cam = torch.sum(weights[:, None, None] * act, dim=0)
            cam = torch.relu(cam).numpy()
            if np.max(cam) > 0:
                cam = cam / np.max(cam)
        finally:
            h_fwd.remove()
            h_bwd.remove()

        # Overlay Grad-CAM on original image
        cam_resized = cv2.resize(cam, (orig_bgr.shape[1], orig_bgr.shape[0]))
        high_act_pct = round(float(np.mean(cam_resized > 0.55) * 100.0), 1)
        heatmap_color = cv2.applyColorMap(np.uint8(255 * cam_resized), cv2.COLORMAP_JET)
        overlay = cv2.addWeighted(orig_bgr, 0.58, heatmap_color, 0.42, 0)

        hmap_dir = settings.UPLOADS_DIR / "heatmaps"
        hmap_dir.mkdir(parents=True, exist_ok=True)
        hmap_name = f"gradcam_{uuid.uuid4().hex[:10]}.jpg"
        cv2.imwrite(str(hmap_dir / hmap_name), overlay)

        pred_label = classes[pred_idx]
        crop_guess = pred_label.split()[0].replace("_", " ").title()
        guidance_key = "healthy" if pred_label.lower().endswith("leaf") and "blight" not in pred_label.lower() and "spot" not in pred_label.lower() and "mold" not in pred_label.lower() and "rust" not in pred_label.lower() and "scab" not in pred_label.lower() else "early blight"
        for k in DISEASE_GUIDANCE:
            if k in pred_label.lower():
                guidance_key = k
                break
        info = DISEASE_GUIDANCE[guidance_key]

        return {
            "data_source_type": "Model Prediction",
            "crop_name": crop_guess,
            "disease_name": pred_label,
            "confidence_pct": round(float(probs[pred_idx].item()) * 100.0, 1),
            "top_3": [
                {"label": classes[i], "confidence_pct": round(float(probs[i].item()) * 100.0, 1)}
                for i in torch.topk(probs, k=min(3, len(classes))).indices.tolist()
            ],
            "heatmap_url": f"/uploads/heatmaps/{hmap_name}",
            "indicative_attention_area_pct": high_act_pct,
            "severity_disclaimer": "Grad-CAM highlights regions driving the classifier's prediction. PlantDoc does not include pixel-level severity ground truth, so this percentage is an indicative attention area—not a calibrated clinical severity score.",
            "symptoms": info["symptoms"],
            "preventive_measures": info["preventive"],
            "model_version": "mobilenet_v2_plantdoc_v1",
        }

    def predict_pest(self, image_path: Path) -> Dict[str, Any]:
        if self._pest_model is None:
            self._pest_model = self._load_vision_model(settings.MODELS_DIR / "pest_detection" / "pest_cnn.pt")

        model = self._pest_model["model"]
        classes: List[str] = self._pest_model["classes"]
        img_size: int = self._pest_model["img_size"]

        tf = transforms.Compose([
            transforms.Resize((img_size, img_size)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])
        with Image.open(image_path) as im:
            tensor = tf(im.convert("RGB")).unsqueeze(0)
        with torch.no_grad():
            probs = torch.softmax(model(tensor), dim=1)[0]
            pred_idx = int(torch.argmax(probs).item())

        pest = classes[pred_idx]
        guide = PEST_GUIDANCE.get(pest.lower(), {"risk": "Medium", "crops": ["Multiple crops"], "advice": "Monitor field boundaries and consult an agricultural expert before spraying."})
        return {
            "data_source_type": "Model Prediction",
            "pest_name": pest.title(),
            "confidence_pct": round(float(probs[pred_idx].item()) * 100.0, 1),
            "risk_indicator": guide["risk"],
            "affected_crops": guide["crops"],
            "preventive_guidance": guide["advice"],
            "model_version": "mobilenet_v2_pest12_v1",
        }


ml_service = MLService()
