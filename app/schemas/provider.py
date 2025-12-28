"""
Provider schemas
"""
from pydantic import BaseModel, EmailStr
from typing import Optional, Dict, Any
from datetime import datetime


class ProviderCreate(BaseModel):
    """Provider creation schema"""
    company_name: str
    registration_number: Optional[str] = None
    gstin: Optional[str] = None
    contact_email: EmailStr
    contact_phone: str
    address: Optional[str] = None
    compliance_documents: Optional[Dict[str, Any]] = None


class ProviderResponse(BaseModel):
    """Provider response schema"""
    id: int
    user_id: int
    company_name: str
    registration_number: Optional[str] = None
    gstin: Optional[str] = None
    contact_email: str
    contact_phone: str
    address: Optional[str] = None
    is_approved: bool
    api_key: Optional[str] = None
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class ProviderUpdate(BaseModel):
    """Provider update schema"""
    company_name: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = None
    address: Optional[str] = None
    compliance_documents: Optional[Dict[str, Any]] = None

