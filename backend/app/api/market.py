from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import MarketPrice, PricePrediction, User
from app.services.ml_service import ml_service
from app.services.notification_service import create_notification

router = APIRouter(prefix="/api/market", tags=["Market Intelligence & Price Forecasting"])


class PriceAlertRequest(BaseModel):
    crop_name: str
    market_name: str
    target_modal_price_quintal: float


@router.get("/prices")
def list_market_prices(
    crop: Optional[str] = None,
    state: Optional[str] = None,
    market: Optional[str] = None,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    q = db.query(MarketPrice)
    if crop:
        q = q.filter(MarketPrice.crop_name.ilike(f"%{crop}%"))
    if state:
        q = q.filter(MarketPrice.state.ilike(f"%{state}%"))
    if market:
        q = q.filter(MarketPrice.market_name.ilike(f"%{market}%"))
    rows = q.order_by(MarketPrice.price_date.desc()).limit(limit).all()

    live_api_records = []
    if settings.DATA_GOV_API_KEY:
        try:
            url = f"https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070?api-key={settings.DATA_GOV_API_KEY}&format=json&limit=20"
            if crop:
                url += f"&filters[commodity]={crop}"
            resp = httpx.get(url, timeout=6.0)
            if resp.ok:
                live_api_records = resp.json().get("records", [])
        except Exception:
            live_api_records = []

    return {
        "data_source_type": "Live API Data" if live_api_records else "Historical Data",
        "live_api_configured": bool(settings.DATA_GOV_API_KEY),
        "live_api_records": live_api_records,
        "records": [
            {
                "id": r.id,
                "crop_name": r.crop_name,
                "market_name": r.market_name,
                "district": r.district,
                "state": r.state,
                "min_price_quintal": r.min_price_quintal,
                "max_price_quintal": r.max_price_quintal,
                "modal_price_quintal": r.modal_price_quintal,
                "arrival_tonnes": r.arrival_tonnes,
                "price_date": r.price_date.date().isoformat(),
                "data_source_type": r.data_source_type,
            }
            for r in rows
        ],
    }


@router.get("/compare")
def compare_mandis(crop: str, db: Session = Depends(get_db)):
    rows = (
        db.query(MarketPrice)
        .filter(MarketPrice.crop_name.ilike(f"%{crop}%"))
        .order_by(MarketPrice.price_date.desc())
        .limit(200)
        .all()
    )
    by_market: Dict[str, MarketPrice] = {}
    for r in rows:
        key = f"{r.market_name}|{r.state}"
        if key not in by_market:
            by_market[key] = r

    mandis = [
        {
            "market_name": m.market_name,
            "district": m.district,
            "state": m.state,
            "modal_price_quintal": m.modal_price_quintal,
            "min_price_quintal": m.min_price_quintal,
            "max_price_quintal": m.max_price_quintal,
            "arrival_tonnes": m.arrival_tonnes,
            "price_date": m.price_date.date().isoformat(),
            "data_source_type": m.data_source_type,
        }
        for m in by_market.values()
    ]
    mandis.sort(key=lambda x: x["modal_price_quintal"], reverse=True)
    return {
        "crop": crop,
        "best_selling_market": mandis[0] if mandis else None,
        "mandi_comparison": mandis,
    }


@router.get("/forecast")
def forecast_mandi_prices(
    crop: str = "Rice",
    market: str = "Bengaluru",
    state: str = "Karnataka",
    horizon_days: int = 7,
    db: Session = Depends(get_db),
):
    hist_desc = (
        db.query(MarketPrice)
        .filter(MarketPrice.crop_name.ilike(f"%{crop}%"))
        .order_by(MarketPrice.price_date.desc())
        .limit(60)
        .all()
    )
    hist = list(reversed(hist_desc))
    if len(hist) < 7:
        raise HTTPException(status_code=503, detail="At least seven stored mandi observations are required for this crop's forecast.")
    recent_prices = [r.modal_price_quintal for r in hist[-14:]]
    arrival_rows = [r.arrival_tonnes for r in hist[-7:] if r.arrival_tonnes is not None]
    if not arrival_rows:
        raise HTTPException(status_code=503, detail="Stored mandi observations have no arrival quantity; the forecast requires a real arrivals value.")
    avg_arrivals = float(sum(arrival_rows) / len(arrival_rows))
    month = datetime.now(timezone.utc).month

    fc = ml_service.forecast_market_price(
        crop=crop,
        state=state,
        recent_prices=recent_prices,
        arrivals_tonnes=avg_arrivals,
        horizon_days=min(14, max(3, horizon_days)),
        month=month,
    )
    if fc["forecast_series"]:
        last_pt = fc["forecast_series"][-1]
        db.add(PricePrediction(
            crop_name=crop,
            market_name=market,
            horizon_days=horizon_days,
            predicted_modal_price_quintal=last_pt["predicted_modal_price_quintal"],
            demand_indicator=fc["demand_indicator"],
            confidence_interval={
                "low": round(last_pt["predicted_modal_price_quintal"] * 0.93, 2),
                "high": round(last_pt["predicted_modal_price_quintal"] * 1.07, 2),
            },
            model_version="agmarknet_xgb_v1",
            data_source_type="Model Prediction",
        ))
        db.commit()

    return {
        "crop": crop,
        "market": market,
        "historical_series": [
            {"date": r.price_date.date().isoformat(), "modal_price_quintal": r.modal_price_quintal, "arrival_tonnes": r.arrival_tonnes, "data_source_type": r.data_source_type}
            for r in hist[-20:]
        ],
        "ai_forecast": fc,
    }


@router.post("/alerts")
def set_price_alert(
    payload: PriceAlertRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    latest = (
        db.query(MarketPrice)
        .filter(MarketPrice.crop_name.ilike(f"%{payload.crop_name}%"))
        .order_by(MarketPrice.price_date.desc())
        .first()
    )
    triggered = bool(latest and latest.modal_price_quintal >= payload.target_modal_price_quintal)
    if triggered:
        create_notification(
            db,
            user_id=current_user.id,
            title=f"Price Alert Triggered: {payload.crop_name}",
            message=f"{payload.crop_name} at {latest.market_name} reached ₹{latest.modal_price_quintal}/qtl (target ₹{payload.target_modal_price_quintal}/qtl).",
            category="price_alert",
        )
    else:
        create_notification(
            db,
            user_id=current_user.id,
            title=f"Price Alert Registered: {payload.crop_name}",
            message=f"You will be notified when {payload.crop_name} crosses ₹{payload.target_modal_price_quintal}/qtl.",
            category="price_alert",
        )
    return {
        "status": "registered",
        "immediately_triggered": triggered,
        "latest_observed_price": latest.modal_price_quintal if latest else None,
    }
