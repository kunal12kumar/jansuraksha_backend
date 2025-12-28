"""
Provider model for service providers (Zomato, Amazon, Banks, etc.)
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base


class Provider(Base):
    """
    Service Provider model - companies that onboard workers
    """
    __tablename__ = "providers"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    
    # Company Information
    company_name = Column(String(255), nullable=False, index=True)
    registration_number = Column(String(100), unique=True, nullable=True)
    gstin = Column(String(15), unique=True, nullable=True)
    
    # Contact
    contact_email = Column(String(255), nullable=False)
    contact_phone = Column(String(15), nullable=False)
    address = Column(Text, nullable=True)
    
    # Compliance
    compliance_documents = Column(JSON, nullable=True)  # Store document URLs/paths
    is_approved = Column(Boolean, default=False)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    
    # API Integration
    api_key = Column(String(255), unique=True, index=True, nullable=True)
    api_secret = Column(String(255), nullable=True)
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="provider_profile", foreign_keys=[user_id])
    workers = relationship("WorkerProvider", back_populates="provider")
    
    def __repr__(self):
        return f"<Provider(id={self.id}, company_name={self.company_name})>"

