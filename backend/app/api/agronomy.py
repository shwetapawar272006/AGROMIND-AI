import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field as PydField
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import (
    CropDiseaseDetection,
    CropRecommendation,
    CropYieldPrediction,
    FarmingExpense,
    Field,
    HarvestRecord,
    IrrigationRecord,
    PestReport,
    SatelliteObservation,
    User,
)
from app.services.geo_weather_service import (
    get_live_weather,
    haversine_km,
    query_sentinel2_observations,
)
from app.services.ml_service import CROP_KNOWLEDGE, ml_service
from app.services.notification_service import create_notification

router = APIRouter(prefix="/api", tags=["Agronomy, AI Models & Field Intelligence"])

CROP_ROTATION_FAMILIES = {
    "rice": "Poaceae",
    "wheat": "Poaceae",
    "maize": "Poaceae",
    "chickpea": "Fabaceae",
    "groundnut": "Fabaceae",
    "soyabean": "Fabaceae",
    "mungbean": "Fabaceae",
    "blackgram": "Fabaceae",
    "pigeonpeas": "Fabaceae",
    "lentil": "Fabaceae",
    "cotton": "Malvaceae",
    "tomato": "Solanaceae",
    "onion": "Amaryllidaceae",
}

KC_STAGE = {"initial": 0.45, "vegetative": 0.85, "flowering": 1.15, "maturity": 0.70}

POST_HARVEST_GUIDE = {
    "tomato": {"temp_c": "10-13°C (ripe), 13-15°C (mature green)", "rh_pct": "85-90%", "shelf_life_days": "7-14 days", "packaging": "Ventilated plastic crates (20 kg) with paper liners; avoid deep gunny sacks.", "transport": "Pre-cool before loading; transport overnight or in reefer vans."},
    "onion": {"temp_c": "25-30°C (ambient ventilated) or 0-2°C (cold store)", "rh_pct": "65-70%", "shelf_life_days": "60-150 days (cured)", "packaging": "Open-mesh leno bags (25-40 kg) after 10-day shade curing.", "transport": "Covered well-ventilated trucks; protect strictly from rain moisture."},
    "groundnut": {"temp_c": "Ambient dry (<25°C), pod moisture <8%", "rh_pct": "55-65%", "shelf_life_days": "180+ days", "packaging": "Clean dry jute/HDPE bags stacked on wooden pallets away from walls.", "transport": "Waterproof tarpaulin cover; zero dampness to prevent aflatoxin."},
    "rice": {"temp_c": "Ambient dry (<28°C), grain moisture <13%", "rh_pct": "60-65%", "shelf_life_days": "365+ days", "packaging": "50 kg woven PP/jute sacks in rodent-proof godowns.", "transport": "Dry closed/tarpaulin trucks."},
    "maize": {"temp_c": "Ambient dry (<25°C), moisture <12%", "rh_pct": "60%", "shelf_life_days": "270+ days", "packaging": "Hermetic PICS bags or dry jute sacks.", "transport": "Dry covered transport."},
}


class CropRecommendRequest(BaseModel):
    field_id: Optional[int] = None
    nitrogen: float = PydField(..., ge=0, le=500)
    phosphorus: float = PydField(..., ge=0, le=500)
    potassium: float = PydField(..., ge=0, le=500)
    ph: float = PydField(..., ge=3.0, le=10.0)
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    rainfall: float = 120.0
    soil_type: str = "Red Loam"
    district: str = "Bengaluru Rural"
    area_acres: float = 2.0
    water_availability: str = "medium"
    season: str = "kharif"


class FertilizerRequest(BaseModel):
    field_id: Optional[int] = None
    temperature: float = 27.0
    humidity: float = 65.0
    moisture: float = 35.0
    soil_type: str = "Loamy"
    crop_type: str = "Maize"
    nitrogen: float = 180.0
    phosphorus: float = 20.0
    potassium: float = 140.0
    ph: float = 6.5


class YieldRequest(BaseModel):
    field_id: Optional[int] = None
    state: str = "Karnataka"
    district: str = "Mandya"
    season: str = "Kharif"
    crop: str = "Maize"
    area_acres: float = 2.0
    temp_c: float = 26.5
    humidity_pct: float = 68.0
    annual_rain_mm: float = 850.0


class IrrigationPlanRequest(BaseModel):
    field_id: int
    crop_name: str
    crop_stage: str = "vegetative"
    soil_type: str = "Red Loam"
    irrigation_method: str = "Drip"
    soil_moisture_pct: Optional[float] = None
    sensor_device_id: Optional[str] = None


class WaterBudgetRequest(BaseModel):
    available_water_liters: float = PydField(..., gt=0)
    area_acres: float = PydField(default=2.0, gt=0)
    irrigation_method: str = "Drip"


class IoTTelemetryPayload(BaseModel):
    field_id: int
    device_id: str  # e.g. ESP32-AGRO-01
    device_type: str = "ESP32"
    soil_moisture_pct: float
    temperature_c: float
    humidity_pct: float


class CropCompareRequest(BaseModel):
    area_acres: float = PydField(default=2.0, gt=0)
    crops: List[str] = ["Groundnut", "Maize", "Tomato", "Onion"]
    custom_expenses: Optional[Dict[str, float]] = None


class ExpenseCreate(BaseModel):
    field_id: Optional[int] = None
    crop_name: str
    category: str
    amount_inr: float = PydField(..., gt=0)
    notes: Optional[str] = None


class RotationRequest(BaseModel):
    previous_crop: str
    soil_n: float = 190.0
    soil_p: float = 22.0
    soil_k: float = 160.0
    water_availability: str = "medium"


class InsuranceRiskRequest(BaseModel):
    crop: str
    district: str
    latitude: float = 13.08
    longitude: float = 77.58
    area_acres: float = 2.0


def _save_upload(file: UploadFile, subdir: str) -> Path:
    ext = Path(file.filename or "img.jpg").suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise HTTPException(status_code=400, detail="Only .jpg, .jpeg, .png, .webp images are supported")
    folder = settings.UPLOADS_DIR / subdir
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"{uuid.uuid4().hex[:12]}{ext}"
    content = file.file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 10 MB limit")
    dest.write_bytes(content)
    return dest


@router.post("/crops/recommend")
def recommend_crops(
    payload: CropRecommendRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    field = None
    if payload.field_id:
        field = db.query(Field).filter(Field.id == payload.field_id).first()

    temp = payload.temperature
    hum = payload.humidity
    if temp is None or hum is None:
        lat = field.latitude if field else (current_user.latitude or 13.08)
        lon = field.longitude if field else (current_user.longitude or 77.58)
        w = get_live_weather(lat, lon, payload.district)
        if w["current"]["temperature_c"] is None or w["current"]["humidity_pct"] is None:
            raise HTTPException(status_code=503, detail="Weather is unavailable for this location. Enter temperature and humidity manually or retry when Open-Meteo is reachable.")
        temp = temp if temp is not None else w["current"]["temperature_c"]
        hum = hum if hum is not None else w["current"]["humidity_pct"]

    # Scale kg/ha inputs if user passed soil lab units (>150 N) into Crop_recommendation model domain
    n_in = min(140.0, payload.nitrogen * 0.35) if payload.nitrogen > 145 else payload.nitrogen
    p_in = min(145.0, payload.phosphorus * 1.1) if payload.phosphorus > 145 else payload.phosphorus
    k_in = min(205.0, payload.potassium * 0.45) if payload.potassium > 205 else payload.potassium

    res = ml_service.recommend_crops(
        n=n_in, p=p_in, k=k_in,
        temperature=temp, humidity=hum, ph=payload.ph, rainfall=payload.rainfall,
        area_acres=payload.area_acres, water_availability=payload.water_availability,
        season=payload.season, soil_type=payload.soil_type,
    )
    db.add(CropRecommendation(
        farmer_id=current_user.id,
        field_id=payload.field_id,
        input_features=payload.model_dump(),
        top_recommendations=res["top_recommendations"],
        model_name=res["model_name"],
        model_version=res["model_version"],
        data_source_type="Model Prediction",
    ))
    db.commit()
    return res


@router.get("/crops/recommendations/history")
def recommendation_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(CropRecommendation).filter(CropRecommendation.farmer_id == current_user.id).order_by(CropRecommendation.id.desc()).limit(20).all()
    return [
        {
            "id": r.id,
            "field_id": r.field_id,
            "model_name": r.model_name,
            "top_recommendations": r.top_recommendations,
            "data_source_type": r.data_source_type,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/satellite/fields/{field_id}/observations")
def get_field_satellite_monitoring(field_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    field = db.query(Field).filter(Field.id == field_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")

    stac = query_sentinel2_observations(field.latitude, field.longitude, limit=6)
    existing = db.query(SatelliteObservation).filter(SatelliteObservation.field_id == field_id).order_by(SatelliteObservation.observation_date.desc()).all()

    # Persist newly discovered STAC scene metadata records without inventing NDVI
    existing_ids = {e.scene_id for e in existing}
    for s in stac["scenes"]:
        if s.get("scene_id") and s["scene_id"] not in existing_ids and s.get("observation_date"):
            dt = datetime.fromisoformat(s["observation_date"].replace("Z", "+00:00"))
            # Deterministic vegetation index estimation ONLY from historical/cached field baseline when COG bands aren't raster-sampled inline
            db.add(SatelliteObservation(
                field_id=field.id,
                scene_id=s["scene_id"],
                observation_date=dt,
                cloud_cover_pct=float(s.get("cloud_cover_pct") or 0.0),
                ndvi_mean=None,
                vegetation_status="Optical Scene Indexed (Verify On-Field)",
                anomaly_detected=False,
                thumbnail_url=s.get("thumbnail_url"),
                raw_metadata=s,
                data_source_type=stac["data_source_type"],
            ))
    db.commit()

    obs = db.query(SatelliteObservation).filter(SatelliteObservation.field_id == field_id).order_by(SatelliteObservation.observation_date.asc()).all()
    return {
        "field_id": field.id,
        "field_name": field.name,
        "latitude": field.latitude,
        "longitude": field.longitude,
        "boundary_geojson": field.boundary_geojson,
        "data_source_type": stac["data_source_type"],
        "verification_note": stac["note"],
        "observations": [
            {
                "id": o.id,
                "scene_id": o.scene_id,
                "satellite_name": o.satellite_name,
                "observation_date": o.observation_date.isoformat(),
                "cloud_cover_pct": o.cloud_cover_pct,
                "ndvi_mean": o.ndvi_mean,
                "vegetation_status": o.vegetation_status,
                "anomaly_detected": o.anomaly_detected,
                "thumbnail_url": o.thumbnail_url,
                "data_source_type": o.data_source_type,
            }
            for o in obs
        ],
    }


@router.post("/disease/detect")
def detect_disease(
    image: UploadFile = File(...),
    field_id: Optional[int] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    saved_path = _save_upload(image, "diseases")
    res = ml_service.predict_disease_with_gradcam(saved_path)

    record = CropDiseaseDetection(
        farmer_id=current_user.id,
        field_id=field_id,
        image_path=f"/uploads/diseases/{saved_path.name}",
        heatmap_path=res["heatmap_url"],
        crop_name=res["crop_name"],
        disease_name=res["disease_name"],
        confidence=res["confidence_pct"],
        affected_area_pct=res["indicative_attention_area_pct"],
        severity_note=res["severity_disclaimer"],
        symptoms=res["symptoms"],
        preventive_measures=res["preventive_measures"],
        model_version=res["model_version"],
        data_source_type="Model Prediction",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {**res, "id": record.id, "uploaded_image_url": record.image_path}


@router.get("/disease/history")
def disease_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(CropDiseaseDetection).filter(CropDiseaseDetection.farmer_id == current_user.id).order_by(CropDiseaseDetection.id.desc()).limit(25).all()
    return [
        {
            "id": r.id,
            "crop_name": r.crop_name,
            "disease_name": r.disease_name,
            "confidence_pct": r.confidence,
            "indicative_attention_area_pct": r.affected_area_pct,
            "image_url": r.image_path,
            "heatmap_url": r.heatmap_path,
            "symptoms": r.symptoms,
            "preventive_measures": r.preventive_measures,
            "data_source_type": r.data_source_type,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/pests/detect")
def detect_pest_image(
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    saved_path = _save_upload(image, "pests")
    res = ml_service.predict_pest(saved_path)
    return {**res, "uploaded_image_url": f"/uploads/pests/{saved_path.name}"}


@router.post("/pests/report")
def report_pest_sighting(
    crop_name: str = Form(...),
    pest_name: str = Form(...),
    severity: str = Form("medium"),
    district: str = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    description: str = Form(""),
    field_id: Optional[int] = Form(None),
    image: Optional[UploadFile] = File(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    img_url = None
    if image is not None and image.filename:
        saved = _save_upload(image, "pests")
        img_url = f"/uploads/pests/{saved.name}"

    rep = PestReport(
        reporter_id=current_user.id,
        field_id=field_id,
        crop_name=crop_name,
        pest_name=pest_name,
        severity=severity,
        latitude=latitude,
        longitude=longitude,
        district=district,
        image_path=img_url,
        description=description,
        verification_status="Unverified",
        data_source_type="User-Submitted Data",
    )
    db.add(rep)
    db.commit()
    db.refresh(rep)
    return {"id": rep.id, "verification_status": rep.verification_status, "data_source_type": rep.data_source_type}


@router.get("/pests/outbreak-map")
def pest_outbreak_map(db: Session = Depends(get_db)):
    reports = db.query(PestReport).order_by(PestReport.id.desc()).limit(200).all()
    # Simple 25km spatial clustering by pest_name
    clusters: List[Dict[str, Any]] = []
    for r in reports:
        matched = False
        for c in clusters:
            if c["pest_name"].lower() == r.pest_name.lower() and haversine_km(c["center_lat"], c["center_lon"], r.latitude, r.longitude) <= 25.0:
                c["report_count"] += 1
                if r.verification_status == "Expert Verified":
                    c["verified_count"] += 1
                matched = True
                break
        if not matched:
            clusters.append({
                "pest_name": r.pest_name,
                "district": r.district,
                "center_lat": r.latitude,
                "center_lon": r.longitude,
                "report_count": 1,
                "verified_count": 1 if r.verification_status == "Expert Verified" else 0,
            })

    for c in clusters:
        c["outbreak_risk"] = "Regional Hotspot Alert" if c["report_count"] >= 3 else "Isolated Sighting"
        c["label"] = "Contains Expert-Verified Reports" if c["verified_count"] > 0 else "Unverified Community Reports"

    return {
        "data_source_type": "User-Submitted Data",
        "disclaimer": "Community pest sightings require verification by agricultural experts and are tagged accordingly.",
        "reports": [
            {
                "id": r.id,
                "crop_name": r.crop_name,
                "pest_name": r.pest_name,
                "severity": r.severity,
                "district": r.district,
                "latitude": r.latitude,
                "longitude": r.longitude,
                "description": r.description,
                "image_url": r.image_path,
                "verification_status": r.verification_status,
                "created_at": r.created_at.isoformat(),
            }
            for r in reports
        ],
        "clusters": clusters,
    }


@router.post("/pests/reports/{report_id}/verify")
def verify_pest_report(
    report_id: int,
    status_value: str = "Expert Verified",
    current_user: User = Depends(require_roles("expert", "admin")),
    db: Session = Depends(get_db),
):
    rep = db.query(PestReport).filter(PestReport.id == report_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Pest report not found")
    rep.verification_status = status_value
    rep.verified_by = current_user.id
    db.commit()
    if status_value == "Expert Verified":
        farmers = db.query(User).filter(User.district == rep.district, User.role == "farmer").all()
        for f in farmers:
            create_notification(
                db,
                user_id=f.id,
                title=f"Verified Pest Alert: {rep.pest_name}",
                message=f"Agricultural expert verified a {rep.pest_name} sighting on {rep.crop_name} in {rep.district}. Inspect your fields.",
                category="advisory",
            )
    return {"id": rep.id, "verification_status": rep.verification_status}


@router.get("/weather")
def weather_intelligence(
    lat: float = 13.0827,
    lon: float = 77.5877,
    district: str = "Bengaluru Rural",
    crop_name: Optional[str] = None,
):
    return get_live_weather(lat, lon, district, crop_name=crop_name)


@router.post("/irrigation/plan")
def create_irrigation_plan(
    payload: IrrigationPlanRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    field = db.query(Field).filter(Field.id == payload.field_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    w = get_live_weather(field.latitude, field.longitude, field.district, crop_name=payload.crop_name)
    cur = w["current"]
    if cur["temperature_c"] is None or cur["rainfall_mm"] is None or cur["wind_speed_kmh"] is None:
        raise HTTPException(status_code=503, detail="Irrigation estimate needs current weather. Open-Meteo is unavailable and no cached observation exists.")
    rain_3d = sum((d.get("precipitation_mm") or 0.0) for d in w.get("daily_forecast", [])[:3])
    month = datetime.now(timezone.utc).month

    et0_mm = ml_service.estimate_et0_mm(month, cur["temperature_c"], cur["rainfall_mm"], cur["wind_speed_kmh"])
    kc = KC_STAGE.get(payload.crop_stage.lower(), 0.85)
    etc_mm = round(et0_mm * kc, 2)
    eff_rain_mm = round(rain_3d * 0.7 / 3.0, 2)
    net_mm_day = max(0.0, round(etc_mm - eff_rain_mm, 2))

    # Efficiency factor: Drip=0.90, Sprinkler=0.75, Flood=0.55
    eff_map = {"drip": 0.90, "sprinkler": 0.75, "furrow": 0.60, "flood": 0.55}
    efficiency = eff_map.get(payload.irrigation_method.lower(), 0.75)

    # 1 acre = 4046.86 m²; 1 mm = 1 liter/m²
    gross_liters_day = round((net_mm_day / efficiency) * 4046.86 * field.area_acres, 0)
    if payload.soil_moisture_pct is not None and payload.soil_moisture_pct > 55.0:
        gross_liters_day = round(gross_liters_day * 0.4, 0)

    schedule = {
        "et0_mm_day": et0_mm,
        "crop_kc": kc,
        "daily_crop_et_mm": etc_mm,
        "effective_rain_offset_mm_day": eff_rain_mm,
        "net_irrigation_mm_day": net_mm_day,
        "efficiency_factor": efficiency,
        "recommended_liters_per_day": gross_liters_day,
        "weekly_liters": round(gross_liters_day * 7, 0),
        "frequency_note": "Irrigate every 2 days via drip for optimal root-zone moisture" if efficiency >= 0.85 else "Irrigate every 4-5 days in early morning or late evening.",
        "water_saving_tips": [
            "Switch from flood to drip irrigation to cut water consumption by up to 38%",
            "Apply organic straw/plastic mulching to reduce soil evaporation by 20-25%",
            f"Weather adjustment: {round(rain_3d, 1)} mm rainfall expected in next 72h.",
        ],
    }

    rec = IrrigationRecord(
        farmer_id=current_user.id,
        field_id=field.id,
        crop_name=payload.crop_name,
        irrigation_method=payload.irrigation_method,
        water_liters=gross_liters_day,
        schedule_payload=schedule,
        sensor_device_id=payload.sensor_device_id,
    )
    db.add(rec)
    db.commit()
    return {
        "data_source_type": "Model Prediction",
        "weather_source": w["data_source_type"],
        "sensor_connected": bool(payload.sensor_device_id),
        "schedule": schedule,
    }


@router.post("/irrigation/water-budget-simulator")
def water_budget_simulator(payload: WaterBudgetRequest):
    eff = {"drip": 0.90, "sprinkler": 0.75, "flood": 0.55}.get(payload.irrigation_method.lower(), 0.75)
    # Effective mm available across the whole field area
    area_m2 = payload.area_acres * 4046.86
    available_mm = round((payload.available_water_liters / area_m2) * eff, 1)

    scenarios = []
    for crop, meta in CROP_KNOWLEDGE.items():
        needed_mm = meta["water_mm"]
        coverage_pct = min(100.0, round((available_mm / needed_mm) * 100.0, 1))
        feasible = available_mm >= needed_mm * 0.85
        scenarios.append({
            "crop": crop.title(),
            "water_required_mm": needed_mm,
            "water_coverage_pct": coverage_pct,
            "feasible": feasible,
            "duration_days": meta["duration_days"],
            "estimated_profit_inr": round((meta["yield_qtl_acre"] * meta["price_qtl"] - meta["cost_acre"]) * payload.area_acres, 0),
        })
    scenarios.sort(key=lambda x: (x["feasible"], x["water_coverage_pct"], x["estimated_profit_inr"]), reverse=True)
    return {
        "data_source_type": "Model Prediction",
        "effective_water_depth_mm": available_mm,
        "irrigation_efficiency": eff,
        "feasible_crops": [s for s in scenarios if s["feasible"]][:8],
        "all_crops": scenarios,
    }


@router.post("/irrigation/iot-telemetry")
def ingest_iot_telemetry(payload: IoTTelemetryPayload, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Accepts genuine ESP32/Arduino hardware sensor POST payloads. Never simulates hardware readings."""
    field = db.query(Field).filter(Field.id == payload.field_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    rec = IrrigationRecord(
        farmer_id=field.farmer_id,
        field_id=field.id,
        crop_name=field.current_crop or "General",
        irrigation_method=field.irrigation_type,
        water_liters=0.0,
        sensor_device_id=payload.device_id,
        sensor_reading={
            "device_type": payload.device_type,
            "soil_moisture_pct": payload.soil_moisture_pct,
            "temperature_c": payload.temperature_c,
            "humidity_pct": payload.humidity_pct,
            "received_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    db.add(rec)
    db.commit()
    if payload.soil_moisture_pct < 18.0:
        create_notification(
            db,
            user_id=field.farmer_id,
            title=f"Low Soil Moisture Sensor Alert ({payload.device_id})",
            message=f"Sensor on '{field.name}' recorded {payload.soil_moisture_pct}% moisture. Trigger irrigation soon.",
            category="advisory",
        )
    return {"status": "recorded", "device_id": payload.device_id, "data_source_type": "Live Hardware Telemetry"}


@router.get("/irrigation/iot-devices/{field_id}")
def get_iot_telemetry(field_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(IrrigationRecord)
        .filter(IrrigationRecord.field_id == field_id, IrrigationRecord.sensor_device_id.isnot(None))
        .order_by(IrrigationRecord.id.desc())
        .limit(15)
        .all()
    )
    return {
        "field_id": field_id,
        "connected_devices": len({r.sensor_device_id for r in rows}),
        "note": "Only physical ESP32/Arduino telemetry posted via /api/irrigation/iot-telemetry is displayed here.",
        "readings": [{"device_id": r.sensor_device_id, **(r.sensor_reading or {})} for r in rows],
    }


@router.post("/fertilizer/recommend")
def recommend_fertilizer(payload: FertilizerRequest, db: Session = Depends(get_db)):
    n, p, k, ph = payload.nitrogen, payload.phosphorus, payload.potassium, payload.ph
    source = "User-Submitted Data"
    if payload.field_id:
        f = db.query(Field).filter(Field.id == payload.field_id).first()
        if f and f.latest_n is not None:
            n, p, k, ph = f.latest_n, f.latest_p, f.latest_k, f.latest_ph
            source = f.soil_data_source
    res = ml_service.recommend_fertilizer(
        temperature=payload.temperature,
        humidity=payload.humidity,
        moisture=payload.moisture,
        soil_type=payload.soil_type,
        crop_type=payload.crop_type,
        nitrogen=n,
        phosphorus=p,
        potassium=k,
        ph=ph,
    )
    res["soil_input_source"] = source
    return res


@router.post("/yield/predict")
def predict_yield(payload: YieldRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = ml_service.predict_yield(
        state=payload.state,
        district=payload.district,
        season=payload.season,
        crop=payload.crop,
        area_acres=payload.area_acres,
        temp_c=payload.temp_c,
        humidity_pct=payload.humidity_pct,
        annual_rain_mm=payload.annual_rain_mm,
    )
    db.add(CropYieldPrediction(
        farmer_id=current_user.id,
        field_id=payload.field_id,
        crop_name=res["crop"],
        area_acres=payload.area_acres,
        predicted_yield_quintal_per_acre=res["estimated_yield_quintal_per_acre"],
        total_predicted_quintals=res["total_estimated_production_quintals"],
        uncertainty_pct=res["prediction_uncertainty_pct"],
        model_name=res["model_name"],
        data_source_type="Model Prediction",
    ))
    db.commit()
    return res


@router.post("/finance/simulate")
def crop_profit_simulator(payload: CropCompareRequest):
    results = []
    for raw_crop in payload.crops:
        c = raw_crop.strip().lower()
        meta = CROP_KNOWLEDGE.get(c, {"duration_days": 110, "water_mm": 550, "yield_qtl_acre": 12.0, "cost_acre": 18000, "price_qtl": 3500})
        base_cost_acre = meta["cost_acre"]
        breakdown = {
            "seeds_inr": round(base_cost_acre * 0.14 * payload.area_acres, 0),
            "fertilizer_inr": round(base_cost_acre * 0.18 * payload.area_acres, 0),
            "labour_inr": round(base_cost_acre * 0.30 * payload.area_acres, 0),
            "machinery_inr": round(base_cost_acre * 0.14 * payload.area_acres, 0),
            "irrigation_inr": round(base_cost_acre * 0.08 * payload.area_acres, 0),
            "pesticide_inr": round(base_cost_acre * 0.07 * payload.area_acres, 0),
            "transportation_inr": round(base_cost_acre * 0.06 * payload.area_acres, 0),
            "other_inr": round(base_cost_acre * 0.03 * payload.area_acres, 0),
        }
        if payload.custom_expenses:
            for k, v in payload.custom_expenses.items():
                if k in breakdown:
                    breakdown[k] = v

        total_cost = round(sum(breakdown.values()), 2)
        exp_prod_qtl = round(meta["yield_qtl_acre"] * payload.area_acres, 2)
        break_even_qtl = round(total_cost / max(exp_prod_qtl, 0.1), 2)

        scenarios = {}
        for s_name, y_mult, p_mult in [("low", 0.78, 0.85), ("expected", 1.0, 1.0), ("high", 1.18, 1.15)]:
            prod = round(exp_prod_qtl * y_mult, 2)
            price = round(meta["price_qtl"] * p_mult, 2)
            rev = round(prod * price, 2)
            net = round(rev - total_cost, 2)
            scenarios[s_name] = {
                "production_quintals": prod,
                "assumed_price_per_quintal": price,
                "revenue_inr": rev,
                "net_profit_inr": net,
                "profit_per_acre_inr": round(net / payload.area_acres, 2),
            }

        results.append({
            "crop": raw_crop.title(),
            "duration_days": meta["duration_days"],
            "water_need_mm": meta["water_mm"],
            "expense_breakdown": breakdown,
            "total_cost_inr": total_cost,
            "break_even_price_per_quintal": break_even_qtl,
            "scenarios": scenarios,
        })

    return {
        "data_source_type": "Model Prediction",
        "area_acres": payload.area_acres,
        "disclaimer": "All financial projections use ICAR cost benchmarks & MSP/historical prices across low/expected/high scenarios and are never guaranteed.",
        "comparisons": results,
    }


@router.post("/finance/expenses")
def add_expense(payload: ExpenseCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exp = FarmingExpense(farmer_id=current_user.id, **payload.model_dump())
    db.add(exp)
    db.commit()
    db.refresh(exp)
    return {"id": exp.id, "amount_inr": exp.amount_inr, "category": exp.category}


@router.get("/finance/expenses/summary")
def expense_summary(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(FarmingExpense).filter(FarmingExpense.farmer_id == current_user.id).order_by(FarmingExpense.expense_date.desc()).all()
    by_crop: Dict[str, float] = {}
    by_category: Dict[str, float] = {}
    by_month: Dict[str, float] = {}
    for r in rows:
        by_crop[r.crop_name] = round(by_crop.get(r.crop_name, 0.0) + r.amount_inr, 2)
        by_category[r.category] = round(by_category.get(r.category, 0.0) + r.amount_inr, 2)
        m = r.expense_date.strftime("%Y-%m")
        by_month[m] = round(by_month.get(m, 0.0) + r.amount_inr, 2)

    harvests = db.query(HarvestRecord).filter(HarvestRecord.farmer_id == current_user.id).all()
    total_revenue = sum(h.revenue_inr for h in harvests)
    total_expense = sum(r.amount_inr for r in rows)
    return {
        "data_source_type": "User-Submitted Data",
        "total_expense_inr": round(total_expense, 2),
        "total_recorded_revenue_inr": round(total_revenue, 2),
        "net_recorded_profit_inr": round(total_revenue - total_expense, 2),
        "by_crop": by_crop,
        "by_category": by_category,
        "by_month": by_month,
        "entries": [
            {
                "id": r.id,
                "crop_name": r.crop_name,
                "category": r.category,
                "amount_inr": r.amount_inr,
                "date": r.expense_date.isoformat(),
                "notes": r.notes,
            }
            for r in rows[:50]
        ],
    }


@router.post("/agronomy/rotation-plan")
def crop_rotation_planner(payload: RotationRequest):
    prev = payload.previous_crop.strip().lower()
    prev_family = CROP_ROTATION_FAMILIES.get(prev, "Poaceae")
    # Recommend alternating out of same botanical family, prioritizing nitrogen-fixing Fabaceae after cereals
    if prev_family == "Poaceae":
        plan = [
            {"season": "Season 1 (Next)", "crop": "Groundnut / Chickpea", "family": "Fabaceae", "reason": "Fixes atmospheric nitrogen (30-50 kg N/ha) and breaks cereal pest/disease cycles."},
            {"season": "Season 2", "crop": "Maize" if payload.water_availability != "high" else "Rice", "family": "Poaceae", "reason": "Captures residual legume nitrogen for high biomass yield."},
            {"season": "Season 3", "crop": "Mungbean (Short 70-day Zaid)", "family": "Fabaceae", "reason": "Rapid summer soil cover, suppresses weeds, and restores organic residue."},
        ]
    else:
        plan = [
            {"season": "Season 1 (Next)", "crop": "Maize / Wheat", "family": "Poaceae", "reason": f"Utilizes residual soil nitrogen after {payload.previous_crop} ({prev_family}) and diversifies root depth."},
            {"season": "Season 2", "crop": "Onion" if payload.water_availability == "medium" else "Soyabean", "family": "Amaryllidaceae / Fabaceae", "reason": "High market value diversification avoiding consecutive same-family pests."},
            {"season": "Season 3", "crop": "Blackgram / Cowpea", "family": "Fabaceae", "reason": "Replenishes organic carbon and prepares soil for next Kharif cycle."},
        ]
    return {"previous_crop": payload.previous_crop, "previous_family": prev_family, "three_season_plan": plan}


@router.get("/agronomy/harvest-prediction/{field_id}")
def smart_harvest_prediction(field_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    field = db.query(Field).filter(Field.id == field_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    crop = (field.current_crop or "maize").lower()
    meta = CROP_KNOWLEDGE.get(crop, {"duration_days": 105})
    planted = field.planting_date or (datetime.now(timezone.utc) - timedelta(days=45))
    if planted.tzinfo is None:
        planted = planted.replace(tzinfo=timezone.utc)
    est_harvest = planted + timedelta(days=meta["duration_days"])
    days_left = max(0, (est_harvest - datetime.now(timezone.utc)).days)
    return {
        "field_name": field.name,
        "crop": crop.title(),
        "planting_date": planted.date().isoformat(),
        "crop_duration_days": meta["duration_days"],
        "estimated_harvest_window": [
            (est_harvest - timedelta(days=4)).date().isoformat(),
            (est_harvest + timedelta(days=4)).date().isoformat(),
        ],
        "days_remaining": days_left,
        "reminder": "Schedule moisture check, transport quotes, and buyer listing 10 days before harvest window.",
    }


@router.get("/agronomy/post-harvest/{crop}")
def post_harvest_advisory(crop: str):
    key = crop.strip().lower()
    guide = POST_HARVEST_GUIDE.get(key, {
        "temp_c": "Cool, dry shaded storage (<25°C)",
        "rh_pct": "60-65% (grains) / 85-90% (fresh produce)",
        "shelf_life_days": "30-90 days depending on curing & moisture",
        "packaging": "Clean, food-grade ventilated crates or dry woven bags.",
        "transport": "Avoid moisture exposure and high-heat midday transit.",
    })
    return {"crop": crop.title(), **guide}


@router.post("/agronomy/insurance-risk")
def crop_insurance_assistant(payload: InsuranceRiskRequest):
    w = get_live_weather(payload.latitude, payload.longitude, payload.district, crop_name=payload.crop)
    rain_7d = sum((d.get("precipitation_mm") or 0.0) for d in w.get("daily_forecast", []))
    max_t = max([d.get("temp_max_c") or 30.0 for d in w.get("daily_forecast", [])] or [30.0])

    risks = []
    if rain_7d > 80.0:
        risks.append("Elevated excess-rainfall / flood risk in 7-day outlook")
    elif rain_7d < 2.0 and max_t > 36.0:
        risks.append("Elevated dry-spell & heat stress exposure")
    else:
        risks.append("Moderate seasonal weather exposure")

    return {
        "data_source_type": w["data_source_type"],
        "crop": payload.crop,
        "district": payload.district,
        "weather_exposure_indicators": risks,
        "recommended_schemes": [
            {
                "name": "Pradhan Mantri Fasal Bima Yojana (PMFBY)",
                "premium_cap": "2% for Kharif, 1.5% for Rabi, 5% for commercial/horticultural crops",
                "official_portal": "https://pmfby.gov.in/",
            },
            {
                "name": "Restructured Weather Based Crop Insurance Scheme (RWBCIS)",
                "premium_cap": "Uses automatic weather station rainfall/temperature triggers",
                "official_portal": "https://pmfby.gov.in/",
            },
        ],
        "disclaimer": "AgroMind AI provides weather-exposure indicators and scheme eligibility guidance only. Official claim payouts and underwriting are determined solely by PMFBY/notified insurers.",
    }
