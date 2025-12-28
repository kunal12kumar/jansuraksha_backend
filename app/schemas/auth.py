"""
Authentication schemas
"""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime
from app.models.user import UserRole


class Token(BaseModel):
    """JWT token response"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Token payload data"""
    user_id: Optional[int] = None
    email: Optional[str] = None
    role: Optional[str] = None


class UserLogin(BaseModel):
    """Login request schema"""
    email: Optional[EmailStr] = None
    mobile: Optional[str] = None
    password: Optional[str] = None
    otp: Optional[str] = None
    login_method: str = Field(..., description="email_password, mobile_otp, or mobile_password")


class UserSignup(BaseModel):
    """Signup request schema"""
    email: Optional[EmailStr] = None
    mobile: Optional[str] = Field(None, min_length=10, max_length=15)
    password: Optional[str] = None
    full_name: str = Field(..., min_length=1, max_length=255)
    role: UserRole
    otp: Optional[str] = None  # Required for mobile signup


class OTPRequest(BaseModel):
    """OTP request schema"""
    mobile: Optional[str] = Field(None, min_length=10, max_length=15)
    email: Optional[EmailStr] = None
    purpose: str = Field(..., description="signup, login, email_verification, or reset_password")


class OTPVerify(BaseModel):
    """OTP verification schema"""
    email: Optional[str] = None  # For email verification
    mobile: Optional[str] = Field(None, min_length=10, max_length=15)  # For mobile verification
    otp: str = Field(..., min_length=4, max_length=6)
    purpose: str


class PasswordResetRequest(BaseModel):
    """Password reset request"""
    email: Optional[EmailStr] = None
    mobile: Optional[str] = None


class PasswordReset(BaseModel):
    """Password reset confirmation"""
    token: str
    new_password: str = Field(..., min_length=8)
    otp: Optional[str] = None  # If using mobile reset

