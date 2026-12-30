import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import qrcode
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field as PydField
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import (
    CropRecommendation,
    Field,
    LaboratoryProfile,
    SoilBooking,
    SoilReport,
    SoilSample,
    User,
)
from app.services.geo_weather_service import get_live_weather, get_soilgrids_reference, haversine_km
from app.services.ml_service import ml_service
from app.services.notification_service import create_notification
from app.services.audit_service import log_audit

router = APIRouter(prefix="/api", tags=["Fields & Smart Soil Network"])


class FieldCreate(BaseModel):
    name: str
    area_acres: float = PydField(..., gt=0)
    soil_type: str = "Red Loam"
    irrigation_type: str = "Drip"
    water_availability: str = "medium"
    state: str
    district: str
    latitude: float
    longitude: float
    boundary_geojson: Optional[Dict[str, Any]] = None
    current_crop: Optional[str] = None


class SoilBookingCreate(BaseModel):
    field_id: int
    lab_id: int
    scheduled_date: Optional[datetime] = None
    notes: Optional[str] = None


class QROtpVerify(BaseModel):
    qr_payload: str
    otp_code: str
    latitude: float = PydField(..., ge=-90, le=90)
    longitude: float = PydField(..., ge=-180, le=180)
    depth_cm: float = PydField(15.0, gt=0, le=100)


class QRScan(BaseModel):
    qr_payload: str = PydField(..., min_length=20, max_length=500)


class AssignAgent(BaseModel):
    agent_id: int


class SoilReportUpload(BaseModel):
    nitrogen: float = PydField(..., ge=0, le=5000)
    phosphorus: float = PydField(..., ge=0, le=2000)
    potassium: float = PydField(..., ge=0, le=5000)
    ph: float = PydField(..., ge=0, le=14)
    organic_carbon: float = PydField(..., ge=0, le=20)
    electrical_conductivity: float = PydField(..., ge=0, le=100)
    moisture_pct: float = PydField(..., ge=0, le=100)
    zinc_ppm: float = PydField(..., ge=0, le=10000)
    iron_ppm: float = PydField(..., ge=0, le=100000)
    recommendations_text: Optional[str] = None


SOIL_STAGES = ("Booked", "Agent Assigned", "Sample Collected", "In Transit", "Received by Lab", "Testing in Progress", "Report Generated")


def _digest_secret(value: str, purpose: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), f"soil:{purpose}:{value}".encode(), hashlib.sha256).hexdigest()


def _qr_image_data(path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    image_path = Path(path).resolve()
    qr_root = (settings.REPORTS_DIR.parent / "private_soil_qr").resolve()
    if qr_root not in image_path.parents or not image_path.is_file():
        return None
    return "data:image/png;base64," + base64.b64encode(image_path.read_bytes()).decode("ascii")


def _booking_for_actor(booking_id: int, current_user: User, db: Session) -> SoilBooking:
    booking = db.query(SoilBooking).filter(SoilBooking.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Soil booking not found")
    sample = db.query(SoilSample).filter(SoilSample.booking_id == booking.id).first()
    if current_user.role == "farmer" and booking.farmer_id != current_user.id:
        raise HTTPException(status_code=404, detail="Soil booking not found")
    if current_user.role == "lab":
        lab = db.query(LaboratoryProfile).filter(LaboratoryProfile.user_id == current_user.id).first()
        if not lab or lab.id != booking.lab_id:
            raise HTTPException(status_code=403, detail="This sample is assigned to another laboratory")
    if current_user.role == "collection_agent" and (not sample or sample.agent_id != current_user.id):
        raise HTTPException(status_code=403, detail="This sample is not assigned to you")
    return booking


def _change_status(booking: SoilBooking, sample: SoilSample, new_status: str, actor: User) -> None:
    current_index = SOIL_STAGES.index(booking.status) if booking.status in SOIL_STAGES else -1
    if current_index < 0 or current_index + 1 >= len(SOIL_STAGES) or SOIL_STAGES[current_index + 1] != new_status:
        raise HTTPException(status_code=409, detail=f"Invalid soil sample transition: {booking.status} → {new_status}")
    now = datetime.now(timezone.utc)
    booking.status = new_status
    history = list(sample.status_history or [])
    history.append({"status": new_status, "at": now.isoformat(), "by": actor.full_name, "user_id": actor.id})
    sample.status_history = history


def _notify_soil_status(db: Session, booking: SoilBooking, status_text: str, detail: str) -> None:
    create_notification(
        db, user_id=booking.farmer_id, title=f"Soil sample: {status_text}", message=detail,
        category="soil_report", meta={"entity_type": "soil_booking", "booking_id": booking.id, "status": status_text},
    )


def _generate_soil_pdf(report: SoilReport, field: Field, farmer: User, lab_name: str) -> str:
    filename = f"soil_report_{report.id}_{field.id}.pdf"
    private_dir = settings.REPORTS_DIR.parent / "private_lab_reports"
    private_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = private_dir / filename
    c = canvas.Canvas(str(pdf_path), pagesize=A4)
    w, h = A4
    c.setFont("Helvetica-Bold", 18)
    c.drawString(50, h - 55, "AgroMind AI — Verified Soil Health Report")
    c.setFont("Helvetica", 10)
    c.drawString(50, h - 75, f"Data Provenance: {report.data_source_type} | Lab: {lab_name}")
    c.drawString(50, h - 92, f"Farmer: {farmer.full_name} | Field: {field.name} ({field.area_acres} acres) | {field.district}, {field.state}")
    c.drawString(50, h - 109, f"Report ID: SR-{report.id} | Tested At: {report.tested_at.strftime('%Y-%m-%d %H:%M UTC')}")
    c.line(50, h - 122, w - 50, h - 122)

    y = h - 155
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Soil Nutrient & Physicochemical Analysis")
    y -= 24
    c.setFont("Helvetica", 11)
    rows = [
        ("Available Nitrogen (N)", f"{report.nitrogen} kg/ha"),
        ("Available Phosphorus (P)", f"{report.phosphorus} kg/ha"),
        ("Available Potassium (K)", f"{report.potassium} kg/ha"),
        ("Soil pH", f"{report.ph}"),
        ("Organic Carbon (OC)", f"{report.organic_carbon} %"),
        ("Electrical Conductivity (EC)", f"{report.electrical_conductivity} dS/m"),
        ("Moisture", f"{report.moisture_pct} %"),
        ("Zinc (Zn)", f"{report.zinc_ppm} ppm"),
        ("Iron (Fe)", f"{report.iron_ppm} ppm"),
        ("Composite Soil Health Score", f"{report.health_score} / 100"),
    ]
    for label, val in rows:
        c.drawString(60, y, label)
        c.drawString(300, y, val)
        y -= 20

    y -= 15
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Agronomic Guidance")
    y -= 18
    c.setFont("Helvetica", 10)
    analysis = (report.soil_analysis or {}).get("summary", "")
    guidance = report.recommendations_text or analysis or "No additional laboratory notes were supplied."
    c.drawString(50, y, guidance[:95])
    if len(guidance) > 95:
        c.drawString(50, y - 15, guidance[95:190])
    y -= 42
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "Fertilizer Recommendation Screening")
    y -= 18
    c.setFont("Helvetica", 9)
    for recommendation in (report.fertilizer_recommendations or [])[:4]:
        c.drawString(55, y, str(recommendation)[:110])
        y -= 14
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y - 4, "Suitable Crop Model Results")
    y -= 20
    c.setFont("Helvetica", 9)
    crop_results = (report.crop_recommendations or {}).get("items", [])
    crop_text = ", ".join(str(item.get("crop", "")) for item in crop_results[:5] if item.get("crop"))
    crop_note = (report.crop_recommendations or {}).get("note", "")
    c.drawString(55, y, (crop_text or crop_note or "No model recommendation available.")[:110])
    c.drawString(55, y - 14, "Soil score is a screening aid. Crop recommendations require field and agronomist validation.")
    c.showPage()
    c.save()
    return str(pdf_path)


@router.get("/fields")
def list_fields(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Field)
    if current_user.role == "farmer":
        q = q.filter(Field.farmer_id == current_user.id)
    fields = q.order_by(Field.id.desc()).all()
    return [
        {
            "id": f.id,
            "farmer_id": f.farmer_id,
            "name": f.name,
            "area_acres": f.area_acres,
            "soil_type": f.soil_type,
            "irrigation_type": f.irrigation_type,
            "water_availability": f.water_availability,
            "state": f.state,
            "district": f.district,
            "latitude": f.latitude,
            "longitude": f.longitude,
            "boundary_geojson": f.boundary_geojson,
            "current_crop": f.current_crop,
            "latest_n": f.latest_n,
            "latest_p": f.latest_p,
            "latest_k": f.latest_k,
            "latest_ph": f.latest_ph,
            "latest_oc": f.latest_oc,
            "soil_data_source": f.soil_data_source,
        }
        for f in fields
    ]


@router.post("/fields", status_code=status.HTTP_201_CREATED)
def create_field(
    payload: FieldCreate,
    current_user: User = Depends(require_roles("farmer", "admin")),
    db: Session = Depends(get_db),
):
    field = Field(farmer_id=current_user.id, **payload.model_dump())
    db.add(field)
    db.commit()
    db.refresh(field)
    return {"id": field.id, "name": field.name, "area_acres": field.area_acres, "district": field.district}


@router.get("/soil/labs/nearby")
def discover_nearby_labs(
    lat: float = 13.0827,
    lon: float = 77.5877,
    db: Session = Depends(get_db),
):
    labs = db.query(LaboratoryProfile).all()
    items = []
    for lab in labs:
        dist = haversine_km(lat, lon, lab.latitude, lab.longitude)
        items.append({
            "lab_id": lab.id,
            "user_id": lab.user_id,
            "lab_name": lab.lab_name,
            "accreditation_id": lab.accreditation_id,
            "address": lab.address,
            "district": lab.district,
            "state": lab.state,
            "latitude": lab.latitude,
            "longitude": lab.longitude,
            "distance_km": dist,
            "services": lab.services,
            "charge_inr": lab.charge_inr,
            "turnaround_hours": lab.turnaround_hours,
            "is_accredited": lab.is_accredited,
        })
    items.sort(key=lambda x: x["distance_km"])
    return {"data_source_type": "Live Platform Database", "labs": items}


@router.get("/soil/reference")
def soilgrids_reference(lat: float, lon: float, district: str = "Unknown"):
    return get_soilgrids_reference(lat, lon, district)


@router.post("/soil/bookings", status_code=status.HTTP_201_CREATED)
def create_soil_booking(payload: SoilBookingCreate, current_user: User = Depends(require_roles("farmer")), db: Session = Depends(get_db)):
    field = db.query(Field).filter(Field.id == payload.field_id, Field.farmer_id == current_user.id).first()
    if not field: raise HTTPException(404, "Field not found")
    lab = db.query(LaboratoryProfile).filter(LaboratoryProfile.id == payload.lab_id, LaboratoryProfile.is_accredited == True).first()
    if not lab: raise HTTPException(404, "Accredited laboratory not found")
    code, tag = f"SOIL-{secrets.token_hex(6).upper()}", f"SMP-{secrets.token_hex(8).upper()}"
    otp, qr_payload = f"{secrets.randbelow(900000)+100000}", f"AGROMIND-SOIL-V1:{secrets.token_urlsafe(32)}"
    now = datetime.now(timezone.utc)
    scheduled = payload.scheduled_date or now+timedelta(days=1)
    if scheduled.tzinfo is None: scheduled = scheduled.replace(tzinfo=timezone.utc)
    if scheduled < now or scheduled > now+timedelta(days=30): raise HTTPException(422,"Scheduled collection must be within the next 30 days")
    expires = scheduled+timedelta(days=1)
    qr_dir = settings.REPORTS_DIR.parent / "private_soil_qr"; qr_dir.mkdir(parents=True, exist_ok=True)
    qr_filename = f"{tag}.png"; qr_path = qr_dir / qr_filename; qrcode.make(qr_payload).save(qr_path)
    booking = SoilBooking(booking_code=code, farmer_id=current_user.id, field_id=field.id, lab_id=lab.id,
        scheduled_date=scheduled, status="Booked", otp_code=_digest_secret(otp,"otp"), otp_expires_at=expires,
        otp_verified=False, qr_payload=_digest_secret(qr_payload,"qr"), qr_image_path=str(qr_path),
        charge_inr=lab.charge_inr, notes=payload.notes)
    db.add(booking); db.flush()
    sample = SoilSample(booking_id=booking.id, sample_tag=tag, status_history=[{"status":"Booked","at":datetime.now(timezone.utc).isoformat(),"by":current_user.full_name,"user_id":current_user.id}])
    db.add(sample); db.commit(); db.refresh(booking)
    log_audit(db, "soil_booking_created", f"soil_booking:{booking.id}", current_user.id, {"sample_tag":tag,"lab_id":lab.id})
    _notify_soil_status(db, booking, "Booked", f"Your soil test booking {code} with {lab.lab_name} is confirmed.")
    create_notification(db, lab.user_id, "New Soil Sample Booking", f"Booking {code} is assigned to your laboratory.", "soil_report", meta={"entity_type":"soil_booking","booking_id":booking.id,"status":"Booked"})
    return {"id":booking.id,"booking_code":code,"sample_tag":tag,"status":booking.status,"otp_code":otp,
            "qr_payload":qr_payload,"qr_image_data":_qr_image_data(booking.qr_image_path),"qr_expires_at":expires.isoformat(),"charge_inr":booking.charge_inr,"lab_name":lab.lab_name}


@router.get("/soil/bookings")
def list_soil_bookings(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q=db.query(SoilBooking)
    if current_user.role=="farmer": q=q.filter(SoilBooking.farmer_id==current_user.id)
    elif current_user.role=="lab":
        lab=db.query(LaboratoryProfile).filter(LaboratoryProfile.user_id==current_user.id).first(); q=q.filter(SoilBooking.lab_id==(lab.id if lab else -1))
    elif current_user.role=="collection_agent": q=q.filter(SoilBooking.id.in_(db.query(SoilSample.booking_id).filter(SoilSample.agent_id==current_user.id)))
    elif current_user.role!="admin": raise HTTPException(403,"Not authorized to view soil bookings")
    result=[]
    for b in q.order_by(SoilBooking.id.desc()).all():
        sample=db.query(SoilSample).filter(SoilSample.booking_id==b.id).first(); lab=db.query(LaboratoryProfile).filter(LaboratoryProfile.id==b.lab_id).first(); field=db.query(Field).filter(Field.id==b.field_id).first(); report=db.query(SoilReport).filter(SoilReport.booking_id==b.id).first()
        agent=db.query(User).filter(User.id==sample.agent_id).first() if sample and sample.agent_id else None
        result.append({"id":b.id,"booking_code":b.booking_code,"field_id":b.field_id,"field_name":field.name if field else None,
          "lab_id":b.lab_id,"lab_name":lab.lab_name if lab else None,"status":b.status,"otp_verified":bool(b.otp_verified),
          "qr_image_data":_qr_image_data(b.qr_image_path) if current_user.role=="farmer" else None,"charge_inr":b.charge_inr,
          "scheduled_date":b.scheduled_date.isoformat() if b.scheduled_date else None,"qr_expires_at":b.otp_expires_at.isoformat() if b.otp_expires_at else None,
          "sample_tag":sample.sample_tag if sample else None,"assigned_agent":agent.full_name if agent else None,
          "otp_verified_at":sample.otp_verified_at.isoformat() if sample and sample.otp_verified_at else None,
          "collected_at":sample.collected_at.isoformat() if sample and sample.collected_at else None,
          "collection_location":{"latitude":sample.collected_latitude,"longitude":sample.collected_longitude,"recorded_at":sample.location_recorded_at.isoformat() if sample.location_recorded_at else None} if sample and sample.collected_latitude is not None else None,
          "status_history":sample.status_history if sample else [],"report_id":report.id if report else None,"report_pdf_url":f"/api/soil/reports/{report.id}/pdf" if report else None,"lab_attachment_available":bool(report and report.lab_attachment_path),
          "soil_report":{"nitrogen":report.nitrogen,"phosphorus":report.phosphorus,"potassium":report.potassium,"ph":report.ph,"organic_carbon":report.organic_carbon,"electrical_conductivity":report.electrical_conductivity,"health_score":report.health_score,"analysis":report.soil_analysis,"fertilizer_recommendations":report.fertilizer_recommendations,"suitable_crops":report.crop_recommendations,"tested_at":report.tested_at.isoformat()} if report else None})
    return result


@router.post("/soil/bookings/scan")
def scan_soil_qr(payload: QRScan, request:Request, current_user: User=Depends(require_roles("lab","collection_agent","admin")), db: Session=Depends(get_db)):
    booking=db.query(SoilBooking).filter(SoilBooking.qr_payload==_digest_secret(payload.qr_payload.strip(),"qr")).first()
    if not booking: raise HTTPException(404,"QR code is invalid")
    expiry=booking.otp_expires_at if booking.otp_expires_at.tzinfo else booking.otp_expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc)>expiry: raise HTTPException(410,"QR code has expired")
    _booking_for_actor(booking.id,current_user,db); sample=db.query(SoilSample).filter(SoilSample.booking_id==booking.id).first()
    log_audit(db,"soil_qr_scanned",f"soil_booking:{booking.id}",current_user.id,{"sample_tag":sample.sample_tag,"status":booking.status},request.client.host if request.client else None)
    field=db.query(Field).filter(Field.id==booking.field_id).first(); lab=db.query(LaboratoryProfile).filter(LaboratoryProfile.id==booking.lab_id).first()
    return {"booking_id":booking.id,"booking_code":booking.booking_code,"sample_tag":sample.sample_tag,"status":booking.status,"field_name":field.name if field else None,"lab_name":lab.lab_name if lab else None,"scheduled_date":booking.scheduled_date.isoformat(),"otp_verified":bool(booking.otp_verified)}


@router.get("/soil/agents")
def list_collection_agents(current_user: User=Depends(require_roles("lab","admin")), db: Session=Depends(get_db)):
    agents=db.query(User).filter(User.role=="collection_agent",User.is_active==True).order_by(User.full_name).all()
    return [{"id":u.id,"full_name":u.full_name} for u in agents]


@router.post("/soil/bookings/{booking_id}/otp")
def issue_collection_otp(booking_id:int,current_user:User=Depends(require_roles("farmer","admin")),db:Session=Depends(get_db)):
    booking=_booking_for_actor(booking_id,current_user,db)
    if booking.status not in {"Booked","Agent Assigned"} or booking.otp_verified:
        raise HTTPException(409,"A collection OTP can only be issued before collection")
    sample=db.query(SoilSample).filter(SoilSample.booking_id==booking.id).first()
    otp=f"{secrets.randbelow(900000)+100000}"
    qr_payload=f"AGROMIND-SOIL-V1:{secrets.token_urlsafe(32)}"
    private_dir=settings.REPORTS_DIR.parent/"private_soil_qr"; private_dir.mkdir(parents=True,exist_ok=True)
    qr_path=private_dir/f"{sample.sample_tag if sample else booking.booking_code}_{secrets.token_hex(6)}.png"
    qrcode.make(qr_payload).save(qr_path)
    old_qr=Path(booking.qr_image_path) if booking.qr_image_path else None
    booking.qr_payload=_digest_secret(qr_payload,"qr")
    booking.qr_image_path=str(qr_path)
    booking.otp_code=_digest_secret(otp,"otp")
    scheduled=booking.scheduled_date if booking.scheduled_date.tzinfo else booking.scheduled_date.replace(tzinfo=timezone.utc)
    booking.otp_expires_at=max(datetime.now(timezone.utc)+timedelta(days=1),scheduled+timedelta(days=1))
    if sample: sample.otp_attempts=0
    db.commit()
    if old_qr and old_qr.parent==private_dir and old_qr.exists(): old_qr.unlink(missing_ok=True)
    log_audit(db,"soil_collection_otp_issued",f"soil_booking:{booking.id}",current_user.id,{"booking_code":booking.booking_code})
    return {"booking_id":booking.id,"otp_code":otp,"qr_image_data":_qr_image_data(booking.qr_image_path),"expires_at":booking.otp_expires_at.isoformat()}


@router.post("/soil/bookings/{booking_id}/assign-agent")
def assign_collection_agent(booking_id:int,payload:AssignAgent,current_user:User=Depends(require_roles("admin","lab")),db:Session=Depends(get_db)):
    booking=_booking_for_actor(booking_id,current_user,db); sample=db.query(SoilSample).filter(SoilSample.booking_id==booking.id).first()
    agent=db.query(User).filter(User.id==payload.agent_id,User.role=="collection_agent",User.is_active==True).first()
    if not agent: raise HTTPException(404,"Active collection agent not found")
    if booking.status!="Booked": raise HTTPException(409,"Agent can only be assigned to a newly booked sample")
    sample.agent_id=agent.id; _change_status(booking,sample,"Agent Assigned",current_user); db.commit()
    log_audit(db,"soil_agent_assigned",f"soil_booking:{booking.id}",current_user.id,{"agent_id":agent.id})
    _notify_soil_status(db,booking,"Agent Assigned",f"A collection agent has been assigned to sample {sample.sample_tag}.")
    create_notification(db,agent.id,"Soil Sample Assigned",f"Sample {sample.sample_tag} is assigned to you for collection.","soil_report",meta={"entity_type":"soil_booking","booking_id":booking.id,"status":booking.status})
    return {"booking_id":booking.id,"sample_tag":sample.sample_tag,"agent":agent.full_name,"status":booking.status}


@router.post("/soil/bookings/{booking_id}/verify-qr-otp")
def verify_qr_and_otp(booking_id:int,payload:QROtpVerify,request:Request,current_user:User=Depends(require_roles("collection_agent","admin")),db:Session=Depends(get_db)):
    booking=_booking_for_actor(booking_id,current_user,db); sample=db.query(SoilSample).filter(SoilSample.booking_id==booking.id).first()
    field=db.query(Field).filter(Field.id==booking.field_id).first()
    if not hmac.compare_digest(_digest_secret(payload.qr_payload.strip(),"qr"),booking.qr_payload): raise HTTPException(400,"QR code is invalid")
    expiry=booking.otp_expires_at if booking.otp_expires_at.tzinfo else booking.otp_expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc)>expiry: raise HTTPException(410,"QR code or collection OTP has expired")
    if booking.otp_verified or booking.status!="Agent Assigned": raise HTTPException(409,"Collection verification has already been used or is not assigned")
    if sample.otp_attempts>=5: raise HTTPException(429,"Too many OTP attempts; contact the laboratory")
    if field and haversine_km(payload.latitude,payload.longitude,field.latitude,field.longitude)>10:
        raise HTTPException(422,"Device location is too far from the registered field for collection verification")
    if not hmac.compare_digest(_digest_secret(payload.otp_code.strip(),"otp"),booking.otp_code):
        sample.otp_attempts+=1; db.commit()
        log_audit(db,"soil_otp_failed",f"soil_booking:{booking.id}",current_user.id,{"attempts":sample.otp_attempts},request.client.host if request.client else None)
        raise HTTPException(400,"Invalid collection OTP")
    now=datetime.now(timezone.utc); sample.collected_at=now; sample.otp_verified_at=now; sample.location_recorded_at=now
    sample.collected_latitude=payload.latitude; sample.collected_longitude=payload.longitude; sample.collector_name=current_user.full_name; sample.depth_cm=payload.depth_cm
    booking.otp_verified=True; _change_status(booking,sample,"Sample Collected",current_user); db.commit()
    log_audit(db,"soil_sample_collected",f"soil_booking:{booking.id}",current_user.id,{"sample_tag":sample.sample_tag,"latitude":payload.latitude,"longitude":payload.longitude},request.client.host if request.client else None)
    _notify_soil_status(db,booking,"Sample Collected",f"Sample {sample.sample_tag} was collected and its GPS location recorded.")
    return {"status":booking.status,"otp_verified":True,"verified_at":now.isoformat(),"sample_tag":sample.sample_tag,"collection_location":{"latitude":sample.collected_latitude,"longitude":sample.collected_longitude}}


@router.post("/soil/bookings/{booking_id}/status")
def update_booking_status(booking_id:int,status_value:str,current_user:User=Depends(require_roles("collection_agent","lab","admin")),db:Session=Depends(get_db)):
    booking=_booking_for_actor(booking_id,current_user,db); sample=db.query(SoilSample).filter(SoilSample.booking_id==booking.id).first()
    allowed={("collection_agent","In Transit"):"Sample Collected",("lab","Received by Lab"):"In Transit",("lab","Testing in Progress"):"Received by Lab"}
    if current_user.role=="admin": allowed.update({("admin","In Transit"):"Sample Collected",("admin","Received by Lab"):"In Transit",("admin","Testing in Progress"):"Received by Lab"})
    if allowed.get((current_user.role,status_value))!=booking.status: raise HTTPException(409,"This role cannot make that status transition")
    _change_status(booking,sample,status_value,current_user); db.commit()
    log_audit(db,"soil_status_updated",f"soil_booking:{booking.id}",current_user.id,{"status":status_value})
    _notify_soil_status(db,booking,status_value,f"Soil sample {sample.sample_tag} is now {status_value.lower()}.")
    return {"booking_id":booking.id,"status":booking.status}


def _soil_guidance(payload:SoilReportUpload):
    findings=["Measured pH is within a broadly suitable range for many crops." if 5.5<=payload.ph<=8.2 else ("Acidic soil; verify lime requirement." if payload.ph<5.5 else "Alkaline soil; assess sodicity with an agronomist."),
              "Organic carbon is low; consider tested compost/green manure." if payload.organic_carbon<0.5 else "Organic carbon is at or above the common low-carbon screening threshold."]
    recs=[]
    if payload.nitrogen<280: recs.append("Nitrogen below 280 kg/ha screening threshold; use crop/yield-target split application.")
    if payload.phosphorus<22: recs.append("Phosphorus below 22 kg/ha screening threshold; confirm lab method before basal application.")
    if payload.potassium<140: recs.append("Potassium below 140 kg/ha screening threshold; plan crop-specific K dose.")
    if not recs: recs.append("No NPK screening deficiency detected; base maintenance doses on crop nutrient removal.")
    return " ".join(findings),recs


@router.post("/soil/bookings/{booking_id}/report")
def upload_soil_report(booking_id:int,payload:SoilReportUpload,current_user:User=Depends(require_roles("lab","admin")),db:Session=Depends(get_db)):
    booking=_booking_for_actor(booking_id,current_user,db)
    if booking.status!="Testing in Progress": raise HTTPException(409,"Sample must be received and testing started before report generation")
    field=db.query(Field).filter(Field.id==booking.field_id).first(); farmer=db.query(User).filter(User.id==booking.farmer_id).first(); lab=db.query(LaboratoryProfile).filter(LaboratoryProfile.id==booking.lab_id).first(); sample=db.query(SoilSample).filter(SoilSample.booking_id==booking.id).first()
    if not all((field,farmer,lab,sample)): raise HTTPException(409,"Booking is missing a field, lab, farmer, or sample record")
    analysis,fertilizer=_soil_guidance(payload); score=round(max(0,min(100,100-abs(payload.ph-6.7)*9+min(20,payload.organic_carbon*20))),1)
    crop_recs=[]; crop_note="Crop recommendations unavailable because verified weather inputs could not be obtained."; crop_model=None
    try:
        weather=get_live_weather(field.latitude,field.longitude,field.district)
        rec=ml_service.recommend_crops(n=min(140,payload.nitrogen*.35),p=min(140,payload.phosphorus*1.1),k=min(200,payload.potassium*.45),temperature=weather["current"]["temperature_c"],humidity=weather["current"]["humidity_pct"],ph=payload.ph,rainfall=max(0,sum((d.get("precipitation_mm") or 0) for d in weather.get("daily_forecast",[]))),area_acres=field.area_acres,water_availability=field.water_availability,soil_type=field.soil_type)
        crop_recs=rec.get("top_recommendations",[]); crop_note="ML predictions use lab measurements, field attributes and verified weather."; crop_model=rec
    except Exception: pass
    report=SoilReport(booking_id=booking.id,field_id=field.id,farmer_id=farmer.id,lab_id=lab.id,nitrogen=payload.nitrogen,phosphorus=payload.phosphorus,potassium=payload.potassium,ph=payload.ph,organic_carbon=payload.organic_carbon,electrical_conductivity=payload.electrical_conductivity,moisture_pct=payload.moisture_pct,zinc_ppm=payload.zinc_ppm,iron_ppm=payload.iron_ppm,health_score=score,recommendations_text=payload.recommendations_text,soil_analysis={"summary":analysis,"score_note":"Heuristic screening score; not an accredited lab grade."},fertilizer_recommendations=fertilizer,crop_recommendations={"items":crop_recs,"note":crop_note},data_source_type="Laboratory-Verified Data")
    db.add(report); db.flush(); report.pdf_path=_generate_soil_pdf(report,field,farmer,lab.lab_name)
    if crop_model and crop_recs:
        db.add(CropRecommendation(farmer_id=farmer.id,field_id=field.id,
            input_features={"N":payload.nitrogen,"P":payload.phosphorus,"K":payload.potassium,"ph":payload.ph,"source":"Lab Report","soil_booking_id":booking.id},
            top_recommendations=crop_recs,model_name=crop_model["model_name"],model_version=crop_model.get("model_version","1.0.0"),
            data_source_type="Model Prediction"))
    field.latest_n,field.latest_p,field.latest_k=payload.nitrogen,payload.phosphorus,payload.potassium; field.latest_ph,field.latest_oc,field.soil_data_source=payload.ph,payload.organic_carbon,"Laboratory-Verified Data"
    _change_status(booking,sample,"Report Generated",current_user); db.commit(); db.refresh(report)
    log_audit(db,"soil_report_generated",f"soil_report:{report.id}",current_user.id,{"booking_id":booking.id,"sample_tag":sample.sample_tag,"lab_id":lab.id})
    _notify_soil_status(db,booking,"Report Generated",f"The verified laboratory report for {sample.sample_tag} is ready.")
    return {"report_id":report.id,"health_score":report.health_score,"pdf_url":f"/api/soil/reports/{report.id}/pdf","data_source_type":report.data_source_type,"soil_analysis":report.soil_analysis,"fertilizer_recommendations":fertilizer,"suitable_crop_recommendations":crop_recs,"crop_recommendations_note":crop_note}


@router.get("/soil/reports/{report_id}/pdf")
def download_generated_soil_report(report_id:int,current_user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    report=db.query(SoilReport).filter(SoilReport.id==report_id).first()
    if not report or not report.pdf_path: raise HTTPException(404,"Soil report not found")
    lab=db.query(LaboratoryProfile).filter(LaboratoryProfile.id==report.lab_id).first()
    allowed=current_user.role=="admin" or current_user.id==report.farmer_id or (current_user.role=="lab" and lab and lab.user_id==current_user.id)
    if not allowed: raise HTTPException(404,"Soil report not found")
    path=Path(report.pdf_path).resolve(); private_dir=(settings.REPORTS_DIR.parent/"private_lab_reports").resolve()
    if private_dir not in path.parents or not path.is_file(): raise HTTPException(404,"Soil report not found")
    return FileResponse(path,media_type="application/pdf",filename=f"soil_health_report_{report.id}.pdf")


@router.post("/soil/reports/{report_id}/attachment", status_code=status.HTTP_201_CREATED)
async def upload_verified_lab_attachment(report_id:int, file:UploadFile=File(...), current_user:User=Depends(require_roles("lab","admin")), db:Session=Depends(get_db)):
    report=db.query(SoilReport).filter(SoilReport.id==report_id).first()
    if not report or not report.booking_id: raise HTTPException(404,"Soil report not found")
    booking=_booking_for_actor(report.booking_id,current_user,db)
    if booking.status!="Report Generated": raise HTTPException(409,"The lab report must be generated before adding a signed laboratory attachment")
    if not file.filename or Path(file.filename).suffix.lower()!=".pdf" or file.content_type not in {"application/pdf","application/octet-stream"}:
        raise HTTPException(400,"Only PDF laboratory reports are accepted")
    contents=await file.read(10*1024*1024+1)
    if len(contents)>10*1024*1024: raise HTTPException(413,"Laboratory PDF exceeds the 10 MB limit")
    if not contents.startswith(b"%PDF-") or b"%%EOF" not in contents[-2048:]: raise HTTPException(400,"File is not a complete PDF document")
    private_dir=settings.REPORTS_DIR.parent/"private_lab_reports"; private_dir.mkdir(parents=True,exist_ok=True)
    filename=f"soil_lab_{report.id}_{secrets.token_hex(16)}.pdf"; destination=private_dir/filename
    destination.write_bytes(contents)
    old_path=Path(report.lab_attachment_path) if report.lab_attachment_path else None
    report.lab_attachment_path=str(destination); db.commit()
    if old_path and old_path.parent==private_dir and old_path.exists(): old_path.unlink(missing_ok=True)
    log_audit(db,"soil_lab_attachment_uploaded",f"soil_report:{report.id}",current_user.id,{"booking_id":booking.id,"size_bytes":len(contents)})
    _notify_soil_status(db,booking,"Lab Report Attachment Uploaded",f"A signed laboratory document was added to sample {booking.booking_code}.")
    return {"report_id":report.id,"attachment_available":True,"download_url":f"/api/soil/reports/{report.id}/attachment"}


@router.get("/soil/reports/{report_id}/attachment")
def download_verified_lab_attachment(report_id:int,current_user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    report=db.query(SoilReport).filter(SoilReport.id==report_id).first()
    if not report or not report.lab_attachment_path: raise HTTPException(404,"Signed lab attachment not found")
    lab=db.query(LaboratoryProfile).filter(LaboratoryProfile.id==report.lab_id).first()
    allowed=current_user.role=="admin" or current_user.id==report.farmer_id or (current_user.role=="lab" and lab and lab.user_id==current_user.id)
    if not allowed: raise HTTPException(404,"Signed lab attachment not found")
    path=Path(report.lab_attachment_path).resolve(); private_dir=(settings.REPORTS_DIR.parent/"private_lab_reports").resolve()
    if private_dir not in path.parents or not path.is_file(): raise HTTPException(404,"Signed lab attachment not found")
    return FileResponse(path,media_type="application/pdf",filename=f"soil_report_{report.id}_lab_attachment.pdf")


@router.get("/soil/fields/{field_id}/evolution")
def soil_health_evolution(field_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    field = db.query(Field).filter(Field.id == field_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    if current_user.role == "farmer" and field.farmer_id != current_user.id:
        raise HTTPException(status_code=404, detail="Field not found")
    if current_user.role == "lab":
        lab = db.query(LaboratoryProfile).filter(LaboratoryProfile.user_id == current_user.id).first()
        if not lab or not db.query(SoilBooking.id).filter(SoilBooking.field_id == field_id, SoilBooking.lab_id == lab.id).first():
            raise HTTPException(status_code=404, detail="Field not found")
    elif current_user.role == "collection_agent":
        if not db.query(SoilSample.id).join(SoilBooking, SoilBooking.id == SoilSample.booking_id).filter(SoilBooking.field_id == field_id, SoilSample.agent_id == current_user.id).first():
            raise HTTPException(status_code=404, detail="Field not found")
    elif current_user.role not in {"farmer", "admin"}:
        raise HTTPException(status_code=403, detail="Not authorized to view soil history")
    reports = db.query(SoilReport).filter(SoilReport.field_id == field_id).order_by(SoilReport.tested_at.asc()).all()
    timeline = [
        {
            "report_id": r.id,
            "tested_at": r.tested_at.isoformat(),
            "nitrogen": r.nitrogen,
            "phosphorus": r.phosphorus,
            "potassium": r.potassium,
            "ph": r.ph,
            "organic_carbon": r.organic_carbon,
            "health_score": r.health_score,
            "pdf_url": f"/api/soil/reports/{r.id}/pdf" if r.pdf_path else None,
            "data_source_type": r.data_source_type,
        }
        for r in reports
    ]
    deltas = {}
    guidance = "Collect at least two historical lab reports to track multi-season nutrient evolution."
    if len(timeline) >= 2:
        first, last = timeline[0], timeline[-1]
        deltas = {
            "nitrogen_delta": round(last["nitrogen"] - first["nitrogen"], 2),
            "phosphorus_delta": round(last["phosphorus"] - first["phosphorus"], 2),
            "potassium_delta": round(last["potassium"] - first["potassium"], 2),
            "ph_delta": round(last["ph"] - first["ph"], 2),
            "organic_carbon_delta": round(last["organic_carbon"] - first["organic_carbon"], 3),
            "health_score_delta": round(last["health_score"] - first["health_score"], 1),
        }
        guidance = (
            "Organic carbon improved! Continue green manuring and residue mulching."
            if deltas["organic_carbon_delta"] >= 0
            else "Organic carbon declined over time; incorporate 4 tonnes/acre FYM/compost and rotate with legume crops."
        )
    return {"field_id": field_id, "field_name": field.name, "reports": timeline, "deltas": deltas, "management_guidance": guidance}
