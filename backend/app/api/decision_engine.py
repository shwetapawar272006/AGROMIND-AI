import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import (
    BuyerProfile,
    CropPlan,
    FarmingActivity,
    Field,
    MarketPrice,
    TransportVehicle,
    TransportProvider,
    User,
)
from app.services.geo_weather_service import get_live_weather, haversine_km
from app.services.ml_service import CROP_KNOWLEDGE, ml_service

router = APIRouter(prefix="/api/decision-engine", tags=["Central AgroMind AI Decision Engine"])


class DecisionQuery(BaseModel):
    prompt: str = "I own two acres of land. I have limited water and a budget of ₹40,000. I want to grow something profitable."
    field_id: Optional[int] = None
    area_acres: Optional[float] = None
    budget_inr: Optional[float] = None
    water_availability: Optional[str] = None  # low, medium, high
    season: str = "kharif"
    district: Optional[str] = None
    state: Optional[str] = None


def _parse_constraints(payload: DecisionQuery, field: Optional[Field], user: User) -> Dict[str, Any]:
    text = payload.prompt.lower()
    acres = payload.area_acres
    if acres is None:
        m = re.search(r"(\d+(?:\.\d+)?|one|two|three|four|five)\s*acre", text)
        word_map = {"one": 1.0, "two": 2.0, "three": 3.0, "four": 4.0, "five": 5.0}
        if m:
            raw = m.group(1)
            acres = word_map.get(raw) or float(raw)
        elif field:
            acres = field.area_acres
        else:
            acres = 2.0

    budget = payload.budget_inr
    if budget is None:
        bm = re.search(r"(?:₹|rs\.?|budget\s*of\s*)\s*([\d,]+)", text)
        budget = float(bm.group(1).replace(",", "")) if bm else 40000.0

    water = payload.water_availability
    if water is None:
        if any(w in text for w in ["limited water", "scarce", "low water", "rainfed", "dry"]):
            water = "low"
        elif any(w in text for w in ["abundant", "canal", "high water", "borewell plenty"]):
            water = "high"
        elif field:
            water = field.water_availability
        else:
            water = "medium"

    return {
        "area_acres": acres,
        "budget_inr": budget,
        "water_availability": water,
        "season": payload.season,
        "district": payload.district or (field.district if field else user.district) or "Mandya",
        "state": payload.state or (field.state if field else user.state) or "Karnataka",
        "latitude": field.latitude if field else (user.latitude or 12.52),
        "longitude": field.longitude if field else (user.longitude or 76.89),
    }


@router.post("/plan")
def generate_central_farming_plan(
    payload: DecisionQuery,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    field = db.query(Field).filter(Field.id == payload.field_id, Field.farmer_id == current_user.id).first() if payload.field_id else (
        db.query(Field).filter(Field.farmer_id == current_user.id).first()
    )
    ctx = _parse_constraints(payload, field, current_user)
    weather = get_live_weather(ctx["latitude"], ctx["longitude"], ctx["district"])
    if weather["current"]["temperature_c"] is None or weather["current"]["humidity_pct"] is None:
        raise HTTPException(status_code=503, detail="The decision plan needs weather data. Open-Meteo is unavailable and no cached observation exists.")

    # Soil values from latest lab report / field record or neutral regional default
    n_val = (field.latest_n * 0.35) if (field and field.latest_n) else 52.0
    p_val = (field.latest_p * 1.1) if (field and field.latest_p) else 45.0
    k_val = (field.latest_k * 0.45) if (field and field.latest_k) else 40.0
    ph_val = field.latest_ph if (field and field.latest_ph) else 6.6
    soil_src = field.soil_data_source if field else "Regional Baseline (Book Soil Lab for Verified NPK)"

    rain_est = max(75.0, sum((d.get("precipitation_mm") or 0.0) for d in weather.get("daily_forecast", [])) * 6.0 + 110.0)

    # Candidate evaluation fusing ML crop suitability + Yield ML + Budget + Water + Market + Buyers + Logistics
    ml_rec = ml_service.recommend_crops(
        n=n_val, p=p_val, k=k_val,
        temperature=weather["current"]["temperature_c"],
        humidity=weather["current"]["humidity_pct"],
        ph=ph_val, rainfall=rain_est,
        area_acres=ctx["area_acres"],
        water_availability=ctx["water_availability"],
        season=ctx["season"],
        soil_type=field.soil_type if field else "Red Loam",
    )

    candidate_names = ["groundnut", "maize", "chickpea", "mungbean", "cotton", "onion"]
    for top in ml_rec["top_recommendations"]:
        c_low = top["crop"].lower()
        if c_low not in candidate_names:
            candidate_names.append(c_low)

    ml_probs = {r["crop"].lower(): r["model_confidence_pct"] for r in ml_rec["top_recommendations"]}
    water_cap_mm = {"low": 480, "medium": 800, "high": 1500}.get(ctx["water_availability"], 700)

    buyers = db.query(BuyerProfile).all()
    vehicles = db.query(TransportVehicle).filter(TransportVehicle.is_available == True).all()

    evaluated: List[Dict[str, Any]] = []
    for cname in candidate_names:
        meta = CROP_KNOWLEDGE.get(cname)
        if not meta:
            continue
        est_cost = round(meta["cost_acre"] * ctx["area_acres"], 2)
        budget_fit = 1.0 if est_cost <= ctx["budget_inr"] else max(0.25, ctx["budget_inr"] / est_cost)
        water_fit = 1.0 if meta["water_mm"] <= water_cap_mm else max(0.25, water_cap_mm / meta["water_mm"])

        y_pred = ml_service.predict_yield(
            state=ctx["state"],
            district=ctx["district"],
            season=ctx["season"].title(),
            crop=cname.title(),
            area_acres=ctx["area_acres"],
            temp_c=weather["current"]["temperature_c"],
            humidity_pct=weather["current"]["humidity_pct"],
            annual_rain_mm=850.0,
        )
        # Blend domain baseline with trained regression model for stable crop-scale output
        est_qtl = round(0.65 * (meta["yield_qtl_acre"] * ctx["area_acres"]) + 0.35 * min(meta["yield_qtl_acre"] * ctx["area_acres"] * 1.35, y_pred["total_estimated_production_quintals"]), 2)

        mandi_rows = db.query(MarketPrice).filter(MarketPrice.crop_name.ilike(f"%{cname}%")).order_by(MarketPrice.price_date.desc()).limit(10).all()
        observed_arrivals = [m.arrival_tonnes for m in mandi_rows if m.arrival_tonnes is not None]
        price_fc = ml_service.forecast_market_price(
            cname.title(), ctx["state"], [m.modal_price_quintal for m in reversed(mandi_rows)],
            arrivals_tonnes=sum(observed_arrivals) / len(observed_arrivals), horizon_days=7,
        ) if len(mandi_rows) >= 7 and observed_arrivals else None
        target_price_qtl = meta["price_qtl"]
        if mandi_rows:
            target_price_qtl = round(0.5 * mandi_rows[0].modal_price_quintal + 0.5 * meta["price_qtl"], 2)

        est_rev = round(est_qtl * target_price_qtl, 2)
        est_transport = 2200.0
        if vehicles:
            v = vehicles[0]
            est_transport = round(v.base_charge_inr + 40.0 * v.rate_per_km_inr, 2)

        est_net_profit = round(est_rev - est_cost - est_transport, 2)
        buyer_hits = [
            {"company_name": b.company_name, "category": b.buyer_category}
            for b in buyers
            if cname in [p.lower() for p in (b.preferred_crops or [])]
        ]
        demand_bonus = 1.0 if buyer_hits else 0.55
        ml_bonus = ml_probs.get(cname, 8.0) / 100.0

        roi_score = min(1.0, max(0.0, est_net_profit / max(est_cost, 1000.0) / 2.5))
        overall_score = round((0.30 * budget_fit + 0.30 * water_fit + 0.22 * roi_score + 0.10 * demand_bonus + 0.08 * ml_bonus) * 100.0, 1)

        harvest_dt = (datetime.now(timezone.utc) + timedelta(days=meta["duration_days"])).date().isoformat()
        factor_weights = [
            {"factor": "Budget Fit", "impact_pct": round(budget_fit * 100, 1), "detail": f"Est. ₹{int(est_cost):,} vs ₹{int(ctx['budget_inr']):,} budget"},
            {"factor": "Water Constraint Fit", "impact_pct": round(water_fit * 100, 1), "detail": f"{meta['water_mm']} mm requirement vs '{ctx['water_availability']}' supply"},
            {"factor": "Profitability / ROI", "impact_pct": round(roi_score * 100, 1), "detail": f"Projected net profit ₹{int(est_net_profit):,}"},
            {"factor": "Active Buyer Demand", "impact_pct": round(demand_bonus * 100, 1), "detail": f"{len(buyer_hits)} registered buyer(s) actively procuring"},
        ]

        risks = []
        if est_cost > ctx["budget_inr"]:
            risks.append(f"Estimated cost (₹{int(est_cost):,}) exceeds stated budget by ₹{int(est_cost - ctx['budget_inr']):,}.")
        if meta["water_mm"] > water_cap_mm:
            risks.append(f"Water requirement ({meta['water_mm']} mm) may stress '{ctx['water_availability']}' supply; drip irrigation advised.")
        risks.append("Market prices and yields remain subject to seasonal rainfall & mandi arrival volatility (not guaranteed).")

        evaluated.append({
            "crop": cname.title(),
            "overall_score": overall_score,
            "soil_compatibility": "High" if abs(ph_val - 6.6) <= 0.8 else "Moderate",
            "water_requirement_mm": meta["water_mm"],
            "estimated_expenses_inr": est_cost,
            "estimated_transport_cost_inr": est_transport,
            "estimated_yield_quintals": est_qtl,
            "harvesting_period": f"~{meta['duration_days']} days (est. harvest around {harvest_dt})",
            "potential_selling_markets": [m.market_name for m in mandi_rows[:3]],
            "registered_interested_buyers": buyer_hits[:3],
            "market_demand_outlook": price_fc["demand_indicator"] if price_fc else "Unavailable — no stored mandi observations for this crop",
            "market_price_source": "Historical mandi observations blended with reference estimate" if mandi_rows else "Reference estimate; no crop-specific mandi observation available",
            "latest_mandi_observation_date": mandi_rows[0].price_date.date().isoformat() if mandi_rows else None,
            "estimated_revenue_inr": est_rev,
            "estimated_profit_inr": est_net_profit,
            "explainable_factors": factor_weights,
            "risk_factors": risks,
        })

    evaluated.sort(key=lambda x: x["overall_score"], reverse=True)
    primary = evaluated[0]

    # Save plan & generate starter farming activities
    plan_row = CropPlan(
        farmer_id=current_user.id,
        field_id=field.id if field else None,
        query_prompt=payload.prompt,
        recommended_crop=primary["crop"],
        season=ctx["season"],
        plan_payload={"constraints": ctx, "primary": primary, "alternatives": evaluated[1:4]},
    )
    db.add(plan_row)
    db.flush()

    db.add(FarmingActivity(
        farmer_id=current_user.id,
        plan_id=plan_row.id,
        title=f"Soil prep & basal nutrition for {primary['crop']}",
        activity_type="soil_prep",
        due_date=datetime.now(timezone.utc) + timedelta(days=3),
    ))
    db.commit()

    return {
        "data_source_type": "Model Prediction",
        "constraints_interpreted": ctx,
        "soil_context_source": soil_src,
        "weather_source": weather["data_source_type"],
        "recommended_crop": primary["crop"],
        "primary_plan": primary,
        "alternative_crops": evaluated[1:4],
        "plan_id": plan_row.id,
        "disclaimer": "All yield, cost, revenue, and profit figures are data-driven planning estimates and are NEVER guaranteed.",
    }
