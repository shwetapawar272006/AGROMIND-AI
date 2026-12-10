from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    rate_limit_dependency,
    verify_password,
)
from app.database.session import get_db
from app.models.models import (
    BuyerProfile,
    ExpertProfile,
    FarmerProfile,
    LaboratoryProfile,
    TransportProvider,
    User,
)
from app.schemas.auth import ConsentUpdate, TokenResponse, UserLogin, UserRegister
from app.services.audit_service import log_audit

router = APIRouter(prefix="/api/auth", tags=["Authentication"], dependencies=[Depends(rate_limit_dependency)])

ALLOWED_SELF_ROLES = {"farmer", "lab", "collection_agent", "buyer", "transport", "expert"}


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "phone": user.phone,
        "full_name": user.full_name,
        "role": user.role,
        "preferred_language": user.preferred_language,
        "state": user.state,
        "district": user.district,
        "village": user.village,
        "latitude": user.latitude,
        "longitude": user.longitude,
        "is_verified": user.is_verified,
        "is_demo": user.is_demo,
        "location_consent": user.location_consent,
        "memory_consent": user.memory_consent,
    }


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, request: Request, db: Session = Depends(get_db)):
    if payload.role not in ALLOWED_SELF_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {sorted(ALLOWED_SELF_ROLES)}")

    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    if payload.phone and db.query(User).filter(User.phone == payload.phone).first():
        raise HTTPException(status_code=409, detail="Phone number already registered")

    user = User(
        email=payload.email,
        phone=payload.phone,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role=payload.role,
        preferred_language=payload.preferred_language,
        state=payload.state or "Karnataka",
        district=payload.district or "Bengaluru Rural",
        village=payload.village,
        latitude=payload.latitude if payload.latitude is not None else 13.0827,
        longitude=payload.longitude if payload.longitude is not None else 77.5877,
        location_consent=payload.location_consent,
        memory_consent=payload.memory_consent,
        is_verified=(payload.role == "farmer"),
    )
    db.add(user)
    db.flush()

    if payload.role == "farmer":
        db.add(FarmerProfile(user_id=user.id, total_land_acres=payload.total_land_acres or 2.0))
    elif payload.role == "buyer":
        db.add(
            BuyerProfile(
                user_id=user.id,
                company_name=payload.company_name or f"{payload.full_name} Agro Trading",
                buyer_category=payload.buyer_category or "wholesaler",
            )
        )
    elif payload.role == "lab":
        db.add(
            LaboratoryProfile(
                user_id=user.id,
                lab_name=payload.lab_name or f"{payload.full_name} Soil Lab",
                address=payload.address or f"{user.district}, {user.state}",
                district=user.district or "Bengaluru Rural",
                state=user.state or "Karnataka",
                latitude=user.latitude or 13.0827,
                longitude=user.longitude or 77.5877,
                services=["NPK + pH", "Micronutrients (Zn, Fe)", "Organic Carbon", "EC"],
                charge_inr=350.0,
            )
        )
    elif payload.role == "expert":
        db.add(
            ExpertProfile(
                user_id=user.id,
                specialization=payload.specialization or "Agronomy & Crop Protection",
                qualification=payload.qualification or "M.Sc. Agriculture",
                languages=[payload.preferred_language, "en"],
                availability_slots=["Mon 10:00-12:00", "Wed 14:00-17:00", "Fri 10:00-13:00"],
            )
        )
    elif payload.role == "transport":
        db.add(
            TransportProvider(
                user_id=user.id,
                company_name=payload.company_name or f"{payload.full_name} Agri Logistics",
                base_location=f"{user.district}, {user.state}",
                latitude=user.latitude or 13.0827,
                longitude=user.longitude or 77.5877,
            )
        )

    db.commit()
    db.refresh(user)
    log_audit(
        db,
        action="user_register",
        resource=f"user:{user.id}",
        user_id=user.id,
        details={"role": user.role},
        ip_address=request.client.host if request.client else None,
    )

    access_token = create_access_token({"sub": str(user.id), "role": user.role})
    refresh_token = create_refresh_token({"sub": str(user.id), "role": user.role})
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=_serialize_user(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    log_audit(
        db,
        action="user_login",
        resource=f"user:{user.id}",
        user_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    access_token = create_access_token({"sub": str(user.id), "role": user.role})
    refresh_token = create_refresh_token({"sub": str(user.id), "role": user.role})
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=_serialize_user(user))


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(token: str, db: Session = Depends(get_db)):
    payload = decode_token(token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    user = db.query(User).filter(User.id == int(payload["sub"])).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return TokenResponse(
        access_token=create_access_token({"sub": str(user.id), "role": user.role}),
        refresh_token=create_refresh_token({"sub": str(user.id), "role": user.role}),
        user=_serialize_user(user),
    )


@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.patch("/me")
def update_me(
    payload: ConsentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(current_user, field, val)
    db.commit()
    db.refresh(current_user)
    return _serialize_user(current_user)


@router.get("/demo-accounts")
def list_demo_accounts(db: Session = Depends(get_db)):
    demos = db.query(User).filter(User.is_demo == True).order_by(User.role, User.id).all()
    return {
        "data_source_type": "Demonstration Data",
        "note": "Demo credentials share password 'AgroDemo@2026' for evaluator convenience.",
        "accounts": [
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role,
                "district": u.district,
                "state": u.state,
            }
            for u in demos
        ],
    }
