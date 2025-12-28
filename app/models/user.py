"""
User model for authentication and role management
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.database import Base


class UserRole(str, enum.Enum):
    """User roles in the system"""
    CITIZEN = "citizen"
    WORKER = "worker"
    PROVIDER = "provider"
    BANK = "bank"
    POLICE = "police"
    ADMIN = "admin"


class User(Base):
    """
    User model - stores authentication and profile information
    """
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=True)
    mobile = Column(String(15), unique=True, index=True, nullable=True)
    password_hash = Column(String(255), nullable=True)  # Nullable for OTP-only users
    
    # Profile
    full_name = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), nullable=False, index=True)
    
    # Verification
    email_verified = Column(Boolean, default=False)
    mobile_verified = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    is_suspended = Column(Boolean, default=False)
    
    # Device binding (for workers)
    device_id = Column(String(255), nullable=True)
    device_fingerprint = Column(String(255), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_login = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    worker_profile = relationship("Worker", back_populates="user", uselist=False)
    # Specify foreign_keys to avoid ambiguity (Provider has both user_id and approved_by pointing to users.id)
    # Use primaryjoin to explicitly specify which foreign key to use
    provider_profile = relationship(
        "Provider", 
        back_populates="user", 
        uselist=False,
        primaryjoin="User.id == Provider.user_id"
    )
    
    def __repr__(self):
        return f"<User(id={self.id}, email={self.email}, role={self.role})>"

