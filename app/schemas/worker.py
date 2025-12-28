"""
Worker schemas
"""
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime, date
from app.models.worker import WorkerStatus


class WorkerCreate(BaseModel):
    """Worker creation schema"""
    name: str
    mobile: str
    photo_url: Optional[str] = None
    aadhaar_token: Optional[str] = None  # Tokenized Aadhaar reference
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    device_id: Optional[str] = None
    device_fingerprint: Optional[str] = None
    police_verification_ref: Optional[str] = None
    provider_ids: Optional[List[int]] = None  # List of provider IDs to link


class WorkerResponse(BaseModel):
    """Worker response schema (public safe fields)"""
    id: int
    universal_agent_id: str
    name: str
    photo_url: Optional[str] = None
    mobile: str
    status: WorkerStatus
    police_verification_status: str
    police_verification_expiry: Optional[date] = None
    risk_score: int
    qr_code_url: Optional[str] = None
    created_at: datetime
    last_verified_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class WorkerDetailResponse(WorkerResponse):
    """Detailed worker response (for providers, police, admin)"""
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    device_id: Optional[str] = None
    police_verification_ref: Optional[str] = None
    providers: Optional[List[dict]] = None


class WorkerUpdate(BaseModel):
    """Worker update schema"""
    name: Optional[str] = None
    photo_url: Optional[str] = None
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    police_verification_ref: Optional[str] = None

