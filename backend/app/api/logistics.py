import secrets
from datetime import datetime, timezone
from typing import Optional

import qrcode
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field as PydField
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import (
    ColdStorage,
    ColdStorageBooking,
    Order,
    SoilReport,
    TraceabilityBatch,
    TransportBooking,
    TransportProvider,
    TransportVehicle,
    User,
)
from app.services.geo_weather_service import haversine_km
from app.services.notification_service import create_notification

router = APIRouter(prefix="/api", tags=["Logistics, Cold Storage & Traceability"])


class VehicleCreate(BaseModel):
    vehicle_type: str
    registration_number: str
    capacity_kg: float = PydField(..., gt=0)
    rate_per_km_inr: float = PydField(..., gt=0)
    base_charge_inr: float = 500.0
    has_cold_chain: bool = False


class TransportBookingCreate(BaseModel):
    order_id: Optional[int] = None
    vehicle_id: int
    pickup_location: str
    dropoff_location: str
    distance_km: float = PydField(..., gt=0)
    cargo_weight_kg: float = PydField(..., gt=0)
    pickup_date: Optional[str] = None


class ColdStorageBookCreate(BaseModel):
    storage_id: int
    crop_name: str
    quantity_tons: float = PydField(..., gt=0)
    days: int = PydField(..., gt=0)


@router.get("/logistics/optimize")
def optimize_transport_quotes(
    cargo_weight_kg: float = 1000.0,
    distance_km: float = 45.0,
    pickup_lat: float = 13.08,
    pickup_lon: float = 77.58,
    require_cold_chain: bool = False,
    db: Session = Depends(get_db),
):
    vehicles = db.query(TransportVehicle).filter(TransportVehicle.is_available == True).all()
    quotes = []
    for v in vehicles:
        if v.capacity_kg < cargo_weight_kg:
            continue
        if require_cold_chain and not v.has_cold_chain:
            continue
        prov = db.query(TransportProvider).filter(TransportProvider.id == v.provider_id).first()
        if not prov:
            continue
        dist_from_base = haversine_km(pickup_lat, pickup_lon, prov.latitude, prov.longitude)
        est_cost = round(v.base_charge_inr + (distance_km * v.rate_per_km_inr), 2)
        est_hours = round((dist_from_base + distance_km) / 38.0 + 1.0, 1)
        # Composite score balancing cost, proximity, and provider rating
        score = round(100.0 - min(45.0, est_cost / 250.0) - min(25.0, dist_from_base / 15.0) + prov.rating * 5.0, 1)
        quotes.append({
            "vehicle_id": v.id,
            "provider_id": prov.id,
            "company_name": prov.company_name,
            "vehicle_type": v.vehicle_type,
            "registration_number": v.registration_number,
            "capacity_kg": v.capacity_kg,
            "has_cold_chain": v.has_cold_chain,
            "provider_distance_km": dist_from_base,
            "estimated_cost_inr": est_cost,
            "estimated_delivery_hours": est_hours,
            "rating": prov.rating,
            "optimizer_score": score,
        })
    quotes.sort(key=lambda x: (x["estimated_cost_inr"], x["provider_distance_km"]))
    return {"data_source_type": "Live Platform Database", "recommended_options": quotes}


@router.post("/logistics/vehicles", status_code=status.HTTP_201_CREATED)
def register_vehicle(
    payload: VehicleCreate,
    current_user: User = Depends(require_roles("transport", "admin")),
    db: Session = Depends(get_db),
):
    prov = db.query(TransportProvider).filter(TransportProvider.user_id == current_user.id).first()
    if not prov:
        raise HTTPException(status_code=404, detail="Transport provider profile not found")
    veh = TransportVehicle(provider_id=prov.id, **payload.model_dump())
    db.add(veh)
    db.commit()
    db.refresh(veh)
    return {"id": veh.id, "registration_number": veh.registration_number}


@router.post("/logistics/bookings", status_code=status.HTTP_201_CREATED)
def book_transport(
    payload: TransportBookingCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    veh = db.query(TransportVehicle).filter(TransportVehicle.id == payload.vehicle_id).first()
    if not veh or not veh.is_available:
        raise HTTPException(status_code=400, detail="Vehicle unavailable")
    prov = db.query(TransportProvider).filter(TransportProvider.id == veh.provider_id).first()
    cost = round(veh.base_charge_inr + payload.distance_km * veh.rate_per_km_inr, 2)
    code = f"TRN-{secrets.token_hex(3).upper()}"
    p_date = datetime.fromisoformat(payload.pickup_date) if payload.pickup_date else datetime.now(timezone.utc)

    booking = TransportBooking(
        booking_code=code,
        order_id=payload.order_id,
        requester_id=current_user.id,
        provider_id=prov.id,
        vehicle_id=veh.id,
        pickup_location=payload.pickup_location,
        dropoff_location=payload.dropoff_location,
        distance_km=payload.distance_km,
        cargo_weight_kg=payload.cargo_weight_kg,
        estimated_cost_inr=cost,
        pickup_date=p_date,
        status="Requested",
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)

    create_notification(
        db,
        user_id=prov.user_id,
        title=f"New Pickup Booking {code}",
        message=f"Pickup from {payload.pickup_location} to {payload.dropoff_location} ({payload.cargo_weight_kg} kg, ₹{cost}).",
        category="transport",
    )
    return {"id": booking.id, "booking_code": code, "estimated_cost_inr": cost, "status": booking.status}


@router.get("/logistics/bookings")
def list_transport_bookings(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(TransportBooking)
    if current_user.role == "transport":
        prov = db.query(TransportProvider).filter(TransportProvider.user_id == current_user.id).first()
        if prov:
            q = q.filter(TransportBooking.provider_id == prov.id)
    elif current_user.role != "admin":
        q = q.filter(TransportBooking.requester_id == current_user.id)

    rows = q.order_by(TransportBooking.id.desc()).all()
    return [
        {
            "id": r.id,
            "booking_code": r.booking_code,
            "order_id": r.order_id,
            "pickup_location": r.pickup_location,
            "dropoff_location": r.dropoff_location,
            "distance_km": r.distance_km,
            "cargo_weight_kg": r.cargo_weight_kg,
            "estimated_cost_inr": r.estimated_cost_inr,
            "status": r.status,
            "pickup_date": r.pickup_date.isoformat(),
        }
        for r in rows
    ]


@router.post("/logistics/bookings/{booking_id}/status")
def update_transport_status(
    booking_id: int,
    status_value: str,
    current_user: User = Depends(require_roles("transport", "admin")),
    db: Session = Depends(get_db),
):
    allowed = {"Accepted", "Picked Up", "In Transit", "Delivered"}
    if status_value not in allowed:
        raise HTTPException(status_code=400, detail=f"Allowed statuses: {sorted(allowed)}")
    b = db.query(TransportBooking).filter(TransportBooking.id == booking_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Booking not found")
    b.status = status_value
    if b.order_id:
        ord_row = db.query(Order).filter(Order.id == b.order_id).first()
        if ord_row:
            if status_value == "In Transit":
                ord_row.status = "In Transit"
            elif status_value == "Delivered":
                ord_row.status = "Delivered"
            if ord_row.traceability_code:
                tb = db.query(TraceabilityBatch).filter(TraceabilityBatch.batch_code == ord_row.traceability_code).first()
                if tb:
                    hist = list(tb.handling_history or [])
                    hist.append({"event": f"Logistics {b.booking_code}: {status_value}", "at": datetime.now(timezone.utc).isoformat()})
                    tb.handling_history = hist
    db.commit()
    create_notification(
        db,
        user_id=b.requester_id,
        title=f"Logistics Update: {b.booking_code}",
        message=f"Your shipment status is now '{status_value}'.",
        category="transport",
    )
    return {"booking_id": b.id, "status": b.status}


@router.get("/cold-storage/nearby")
def discover_cold_storage(lat: float = 13.08, lon: float = 77.58, db: Session = Depends(get_db)):
    rows = db.query(ColdStorage).all()
    items = []
    for c in rows:
        dist = haversine_km(lat, lon, c.latitude, c.longitude)
        items.append({
            "id": c.id,
            "name": c.name,
            "district": c.district,
            "state": c.state,
            "distance_km": dist,
            "total_capacity_tons": c.total_capacity_tons,
            "available_capacity_tons": c.available_capacity_tons,
            "charge_per_ton_day_inr": c.charge_per_ton_day_inr,
            "supported_crops": c.supported_crops,
            "temperature_range_c": c.temperature_range_c,
        })
    items.sort(key=lambda x: x["distance_km"])
    return items


@router.post("/cold-storage/book", status_code=status.HTTP_201_CREATED)
def book_cold_storage(
    payload: ColdStorageBookCreate,
    current_user: User = Depends(require_roles("farmer", "buyer", "admin")),
    db: Session = Depends(get_db),
):
    cs = db.query(ColdStorage).filter(ColdStorage.id == payload.storage_id).first()
    if not cs:
        raise HTTPException(status_code=404, detail="Cold storage facility not found")
    if cs.available_capacity_tons < payload.quantity_tons:
        raise HTTPException(status_code=400, detail="Insufficient available cold storage capacity")
    total = round(payload.quantity_tons * payload.days * cs.charge_per_ton_day_inr, 2)
    cs.available_capacity_tons = round(cs.available_capacity_tons - payload.quantity_tons, 2)
    bk = ColdStorageBooking(
        farmer_id=current_user.id,
        storage_id=cs.id,
        crop_name=payload.crop_name,
        quantity_tons=payload.quantity_tons,
        days=payload.days,
        total_charge_inr=total,
        status="Confirmed",
    )
    db.add(bk)
    db.commit()
    db.refresh(bk)
    return {"id": bk.id, "total_charge_inr": total, "status": bk.status}


@router.get("/traceability/{batch_code}")
def get_traceability_batch(batch_code: str, db: Session = Depends(get_db)):
    tb = db.query(TraceabilityBatch).filter(TraceabilityBatch.batch_code == batch_code).first()
    if not tb:
        raise HTTPException(status_code=404, detail="Traceability batch not found")

    if not tb.qr_image_path:
        qr_dir = settings.UPLOADS_DIR / "qrcodes"
        qr_dir.mkdir(parents=True, exist_ok=True)
        fname = f"trace_{tb.batch_code}.png"
        qrcode.make(f"AGROMIND_TRACE:{tb.batch_code}:{tb.crop_name}:{tb.origin_district}").save(qr_dir / fname)
        tb.qr_image_path = f"/uploads/qrcodes/{fname}"
        db.commit()

    farmer = db.query(User).filter(User.id == tb.farmer_id).first()
    soil_rep = db.query(SoilReport).filter(SoilReport.farmer_id == tb.farmer_id).order_by(SoilReport.id.desc()).first()
    return {
        "batch_code": tb.batch_code,
        "crop_name": tb.crop_name,
        "producer": farmer.full_name if farmer else "Registered Farmer",
        "origin_district": tb.origin_district,
        "harvest_date": tb.harvest_date.date().isoformat(),
        "quality_grade": tb.quality_grade,
        "qr_image_url": tb.qr_image_path,
        "handling_history": tb.handling_history,
        "organic_certification_status": "Verified Organic" if tb.organic_claimed else "Conventional / Not Organic-Certified",
        "latest_soil_health_score": soil_rep.health_score if soil_rep else None,
        "data_source_type": "Live Platform Database",
    }
