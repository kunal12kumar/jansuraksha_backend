"""
User schemas
"""
from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime
from app.models.user import UserRole


class UserResponse(BaseModel):
    """User response schema"""
    id: int
    email: Optional[str] = None
    mobile: Optional[str] = None
    full_name: str
    role: UserRole
    email_verified: bool
    mobile_verified: bool
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    """User update schema"""
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None

