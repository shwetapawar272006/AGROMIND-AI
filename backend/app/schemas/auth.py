from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


class UserRegister(BaseModel):
    email: EmailStr
    phone: Optional[str] = None
    full_name: str = Field(..., min_length=2, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = Field(default="farmer")  # farmer, lab, buyer, transport, expert
    preferred_language: str = Field(default="en")
    state: Optional[str] = None
    district: Optional[str] = None
    village: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_consent: bool = True
    memory_consent: bool = True
    # Optional role-specific fields
    company_name: Optional[str] = None
    buyer_category: Optional[str] = None
    lab_name: Optional[str] = None
    address: Optional[str] = None
    specialization: Optional[str] = None
    qualification: Optional[str] = None
    total_land_acres: Optional[float] = 2.0


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]


class ConsentUpdate(BaseModel):
    location_consent: Optional[bool] = None
    memory_consent: Optional[bool] = None
    preferred_language: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
