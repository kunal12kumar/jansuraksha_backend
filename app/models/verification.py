"""
Verification models for tracking verification requests and police verifications
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base


class VerificationLog(Base):
    """
    Log of all verification requests by citizens
    """
    __tablename__ = "verification_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    worker_id = Column(Integer, ForeignKey("workers.id"), nullable=False, index=True)
    
    # Verifier information
    verifier_type = Column(String(50), nullable=False)  # citizen, police, system
    verifier_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    verifier_mobile = Column(String(15), nullable=True)
    
    # Verification method
    verification_method = Column(String(50), nullable=False)  # qr_scan, phone_lookup, manual
    
    # Result
    verification_result = Column(String(50), nullable=False)  # verified, suspended, blacklisted, caution
    risk_score_at_time = Column(Integer, nullable=True)
    
    # Additional data
    meta_data = Column(JSON, nullable=True)  # Store additional context (renamed from metadata to avoid SQLAlchemy conflict)
    
    # Location (if available)
    location_lat = Column(String(20), nullable=True)
    location_lng = Column(String(20), nullable=True)
    
    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    
    # Relationships
    worker = relationship("Worker", back_populates="verification_logs")
    
    def __repr__(self):
        return f"<VerificationLog(id={self.id}, worker_id={self.worker_id}, result={self.verification_result})>"


class PoliceVerification(Base):
    """
    Police verification records for workers
    """
    __tablename__ = "police_verifications"
    
    id = Column(Integer, primary_key=True, index=True)
    worker_id = Column(Integer, ForeignKey("workers.id"), nullable=False, index=True)
    
    # Verification details
    verification_ref = Column(String(100), unique=True, nullable=False, index=True)
    police_station = Column(String(255), nullable=True)
    police_officer_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Status
    status = Column(String(50), default="pending")  # pending, verified, expired, rejected
    verification_date = Column(DateTime(timezone=True), nullable=True)
    expiry_date = Column(DateTime(timezone=True), nullable=True)
    
    # Documents
    verification_document_url = Column(String(500), nullable=True)
    
    # Notes
    notes = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<PoliceVerification(id={self.id}, worker_id={self.worker_id}, status={self.status})>"

