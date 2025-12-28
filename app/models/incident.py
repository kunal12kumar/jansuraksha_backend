"""
Incident model for logging fraud attempts and incidents
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Enum, JSON, Boolean
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.database import Base


class IncidentType(str, enum.Enum):
    """Types of incidents"""
    FRAUD_ATTEMPT = "fraud_attempt"
    TRANSACTION_MISMATCH = "transaction_mismatch"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    VERIFICATION_FAILURE = "verification_failure"
    OTHER = "other"


class IncidentSeverity(str, enum.Enum):
    """Incident severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Incident(Base):
    """
    Incident log for fraud attempts and suspicious activities
    """
    __tablename__ = "incidents"
    
    id = Column(Integer, primary_key=True, index=True)
    worker_id = Column(Integer, ForeignKey("workers.id"), nullable=True, index=True)
    
    # Incident details
    incident_type = Column(Enum(IncidentType), nullable=False)
    severity = Column(Enum(IncidentSeverity), default=IncidentSeverity.MEDIUM)
    
    # Description
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    
    # Context (for AePS transactions, etc.)
    context = Column(JSON, nullable=True)  # Store transaction details, user info, etc.
    
    # Reported by
    reported_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    reported_by_type = Column(String(50), nullable=True)  # citizen, police, system, bank
    
    # Resolution
    is_resolved = Column(Boolean, default=False)
    resolved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    resolution_notes = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    worker = relationship("Worker", back_populates="incidents")
    
    def __repr__(self):
        return f"<Incident(id={self.id}, type={self.incident_type}, severity={self.severity})>"

