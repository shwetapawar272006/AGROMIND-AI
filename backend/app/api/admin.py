from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import (
    AuditLog,
    CropListing,
    DatasetRegistry,
    Field,
    ModelRegistry,
    Order,
    PestReport,
    SoilBooking,
    User,
)
from app.services.notification_service import create_notification

router = APIRouter(prefix="/api/admin", tags=["Admin & Registries"])


class AlertBroadcast(BaseModel):
    title: str
    message: str
    district: str | None = None
    category: str = "emergency"


@router.get("/analytics")
def platform_analytics(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    role_counts = dict(db.query(User.role, func.count(User.id)).group_by(User.role).all())
    total_orders = db.query(func.count(Order.id)).scalar() or 0
    gmv_inr = db.query(func.coalesce(func.sum(Order.total_amount_inr), 0.0)).scalar() or 0.0
    return {
        "data_source_type": "Live Platform Database",
        "users_by_role": role_counts,
        "total_fields": db.query(func.count(Field.id)).scalar() or 0,
        "total_soil_bookings": db.query(func.count(SoilBooking.id)).scalar() or 0,
        "active_listings": db.query(func.count(CropListing.id)).filter(CropListing.status == "Active").scalar() or 0,
        "total_orders": total_orders,
        "gross_merchandise_value_inr": round(float(gmv_inr), 2),
        "unverified_pest_reports": db.query(func.count(PestReport.id)).filter(PestReport.verification_status == "Unverified").scalar() or 0,
    }


@router.get("/users")
def list_users(
    role: str | None = None,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    users = q.order_by(User.id.desc()).limit(100).all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "district": u.district,
            "state": u.state,
            "is_verified": u.is_verified,
            "is_active": u.is_active,
            "is_demo": u.is_demo,
        }
        for u in users
    ]


@router.post("/users/{user_id}/verify")
def verify_user(
    user_id: int,
    verified: bool = True,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_verified = verified
    db.commit()
    return {"id": user.id, "is_verified": user.is_verified}


@router.post("/emergency-alert")
def broadcast_emergency_alert(
    payload: AlertBroadcast,
    current_user: User = Depends(require_roles("admin", "expert")),
    db: Session = Depends(get_db),
):
    q = db.query(User).filter(User.is_active == True)
    if payload.district:
        q = q.filter(User.district == payload.district)
    targets = q.all()
    for user in targets:
        create_notification(
            db,
            user_id=user.id,
            title=payload.title,
            message=payload.message,
            category=payload.category,
            meta={"district": payload.district or "All Districts", "verified_by": current_user.full_name},
        )
    return {"notified_users": len(targets), "district": payload.district or "All"}


@router.get("/datasets")
def list_datasets(db: Session = Depends(get_db)):
    rows = db.query(DatasetRegistry).order_by(DatasetRegistry.id).all()
    return [
        {
            "id": d.id,
            "dataset_name": d.dataset_name,
            "original_source": d.original_source,
            "download_date": d.download_date,
            "file_name": d.file_name,
            "file_size_bytes": d.file_size_bytes,
            "sha256": d.sha256,
            "num_records": d.num_records,
            "features": d.features,
            "target_variable": d.target_variable,
            "license_name": d.license_name,
            "citation": d.citation,
            "preprocessing_status": d.preprocessing_status,
            "model_using": d.model_using,
            "version": d.version,
        }
        for d in rows
    ]


@router.get("/models")
def list_models(db: Session = Depends(get_db)):
    rows = db.query(ModelRegistry).order_by(ModelRegistry.id).all()
    return [
        {
            "id": m.id,
            "model_name": m.model_name,
            "model_version": m.model_version,
            "dataset_version": m.dataset_version,
            "training_date": m.training_date,
            "evaluation_metrics": m.evaluation_metrics,
            "features": m.features,
            "known_limitations": m.known_limitations,
            "artifact_path": m.artifact_path,
        }
        for m in rows
    ]


@router.get("/audit-logs")
def list_audit_logs(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(100).all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "action": r.action,
            "resource": r.resource,
            "details": r.details,
            "ip_address": r.ip_address,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
