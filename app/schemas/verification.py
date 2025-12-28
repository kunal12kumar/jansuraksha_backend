"""
Verification schemas
"""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class VerificationRequest(BaseModel):
    """Verification request schema"""
    worker_id: Optional[int] = None
    universal_agent_id: Optional[str] = None
    mobile: Optional[str] = None
    qr_data: Optional[str] = None
    verification_method: str = "qr_scan"  # qr_scan, phone_lookup, manual
    location_lat: Optional[str] = None
    location_lng: Optional[str] = None


class VerificationResponse(BaseModel):
    """Verification response schema"""
    verified: bool
    worker_id: int
    universal_agent_id: str
    name: str
    photo_url: Optional[str] = None
    status: str  # verified, suspended, blacklisted, caution
    status_color: str  # green, yellow, red
    risk_score: int
    police_verification_status: str
    police_verification_expiry: Optional[datetime] = None
    providers: Optional[list] = None
    message: str
    timestamp: datetime

