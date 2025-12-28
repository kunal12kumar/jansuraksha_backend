"""
Risk scoring model for AI-based risk monitoring
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base


class RiskScore(Base):
    """
    Risk score history for workers (updated by AI engine)
    """
    __tablename__ = "risk_scores"
    
    id = Column(Integer, primary_key=True, index=True)
    worker_id = Column(Integer, ForeignKey("workers.id"), nullable=False, index=True)
    
    # Risk score (0-100, higher = more risk)
    score = Column(Integer, nullable=False)
    
    # Risk factors (encrypted/encoded data from federated learning)
    risk_factors = Column(JSON, nullable=True)
    
    # Model version (for federated learning model tracking)
    model_version = Column(String(50), nullable=True)
    
    # Alert threshold
    alert_threshold = Column(Integer, default=70)  # Alert if score exceeds this
    is_alert_triggered = Column(Integer, default=False)
    
    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    
    # Relationships
    worker = relationship("Worker", back_populates="risk_scores")
    
    def __repr__(self):
        return f"<RiskScore(id={self.id}, worker_id={self.worker_id}, score={self.score})>"

