"""
Police routes - police dashboard and verification management
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.database import get_db
from app.models.user import User
from app.models.worker import Worker, WorkerStatus
from app.models.verification import PoliceVerification
from app.dependencies import require_police
from datetime import datetime, timedelta
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/police", tags=["police"])


class PoliceVerificationCreate(BaseModel):
    worker_id: int
    verification_ref: str
    police_station: Optional[str] = None
    verification_date: Optional[datetime] = None
    expiry_date: Optional[datetime] = None
    verification_document_url: Optional[str] = None
    notes: Optional[str] = None


class WorkerSuspendRequest(BaseModel):
    worker_id: int
    reason: str
    temporary: bool = True
    suspend_until: Optional[datetime] = None


@router.get("/search", response_model=list)
async def search_agent(
    q: str,  # Query: QR code, phone, or Universal Agent ID
    current_user: User = Depends(require_police),
    db: Session = Depends(get_db)
):
    """
    Search agent by QR code, phone number, or Universal Agent ID
    """
    workers = db.query(Worker).filter(
        or_(
            Worker.universal_agent_id.ilike(f"%{q}%"),
            Worker.mobile.ilike(f"%{q}%"),
            Worker.name.ilike(f"%{q}%")
        )
    ).limit(20).all()
    
    results = []
    for worker in workers:
        # Get provider associations
        from app.models.worker import WorkerProvider
        from app.models.provider import Provider
        
        worker_providers = db.query(WorkerProvider).filter(
            WorkerProvider.worker_id == worker.id,
            WorkerProvider.is_active == True
        ).all()
        
        providers = []
        for wp in worker_providers:
            provider = db.query(Provider).filter(Provider.id == wp.provider_id).first()
            if provider:
                providers.append(provider.company_name)
        
        results.append({
            "id": worker.id,
            "universal_agent_id": worker.universal_agent_id,
            "name": worker.name,
            "mobile": worker.mobile,
            "status": worker.status.value,
            "risk_score": worker.risk_score,
            "police_verification_status": worker.police_verification_status,
            "police_verification_expiry": worker.police_verification_expiry,
            "police_verification_ref": worker.police_verification_ref,
            "providers": providers,
            "created_at": worker.created_at
        })
    
    return results


@router.get("/agent/{worker_id}", response_model=dict)
async def get_agent_details(
    worker_id: int,
    current_user: User = Depends(require_police),
    db: Session = Depends(get_db)
):
    """
    Get detailed agent information
    """
    worker = db.query(Worker).filter(Worker.id == worker_id).first()
    if not worker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found"
        )
    
    # Get provider associations
    from app.models.worker import WorkerProvider
    from app.models.provider import Provider
    
    worker_providers = db.query(WorkerProvider).filter(
        WorkerProvider.worker_id == worker.id,
        WorkerProvider.is_active == True
    ).all()
    
    providers = []
    for wp in worker_providers:
        provider = db.query(Provider).filter(Provider.id == wp.provider_id).first()
        if provider:
            providers.append({
                "id": provider.id,
                "company_name": provider.company_name,
                "is_approved": provider.is_approved
            })
    
    # Get verification logs
    from app.models.verification import VerificationLog
    recent_verifications = db.query(VerificationLog).filter(
        VerificationLog.worker_id == worker_id
    ).order_by(VerificationLog.created_at.desc()).limit(10).all()
    
    # Get incidents
    from app.models.incident import Incident
    incidents = db.query(Incident).filter(
        Incident.worker_id == worker_id
    ).order_by(Incident.created_at.desc()).limit(10).all()
    
    return {
        "id": worker.id,
        "universal_agent_id": worker.universal_agent_id,
        "name": worker.name,
        "mobile": worker.mobile,
        "photo_url": worker.photo_url,
        "status": worker.status.value,
        "risk_score": worker.risk_score,
        "police_verification_status": worker.police_verification_status,
        "police_verification_expiry": worker.police_verification_expiry,
        "police_verification_ref": worker.police_verification_ref,
        "address": {
            "line1": worker.address_line1,
            "line2": worker.address_line2,
            "city": worker.city,
            "state": worker.state,
            "pincode": worker.pincode
        },
        "providers": providers,
        "recent_verifications": [
            {
                "id": v.id,
                "verifier_type": v.verifier_type,
                "verification_method": v.verification_method,
                "verification_result": v.verification_result,
                "created_at": v.created_at
            } for v in recent_verifications
        ],
        "incidents": [
            {
                "id": i.id,
                "incident_type": i.incident_type.value,
                "severity": i.severity.value,
                "title": i.title,
                "created_at": i.created_at,
                "is_resolved": i.is_resolved
            } for i in incidents
        ]
    }


@router.post("/verify", response_model=dict)
async def create_police_verification(
    verification_data: PoliceVerificationCreate,
    current_user: User = Depends(require_police),
    db: Session = Depends(get_db)
):
    """
    Create or update police verification record
    """
    worker = db.query(Worker).filter(Worker.id == verification_data.worker_id).first()
    if not worker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Worker not found"
        )
    
    # Check if verification already exists
    existing = db.query(PoliceVerification).filter(
        PoliceVerification.verification_ref == verification_data.verification_ref
    ).first()
    
    if existing:
        # Update existing
        existing.police_station = verification_data.police_station or existing.police_station
        existing.police_officer_id = current_user.id
        existing.status = "verified"
        existing.verification_date = verification_data.verification_date or datetime.utcnow()
        existing.expiry_date = verification_data.expiry_date or (datetime.utcnow() + timedelta(days=365))
        existing.verification_document_url = verification_data.verification_document_url or existing.verification_document_url
        existing.notes = verification_data.notes or existing.notes
        
        db.commit()
        db.refresh(existing)
        
        # Update worker record
        worker.police_verification_status = "verified"
        worker.police_verification_expiry = verification_data.expiry_date.date() if verification_data.expiry_date else (datetime.utcnow() + timedelta(days=365)).date()
        worker.police_verification_ref = verification_data.verification_ref
        db.commit()
        
        return {
            "message": "Police verification updated",
            "verification_id": existing.id,
            "status": "verified"
        }
    else:
        # Create new
        new_verification = PoliceVerification(
            worker_id=verification_data.worker_id,
            verification_ref=verification_data.verification_ref,
            police_station=verification_data.police_station,
            police_officer_id=current_user.id,
            status="verified",
            verification_date=verification_data.verification_date or datetime.utcnow(),
            expiry_date=verification_data.expiry_date or (datetime.utcnow() + timedelta(days=365)),
            verification_document_url=verification_data.verification_document_url,
            notes=verification_data.notes
        )
        
        db.add(new_verification)
        
        # Update worker record
        worker.police_verification_status = "verified"
        worker.police_verification_expiry = verification_data.expiry_date.date() if verification_data.expiry_date else (datetime.utcnow() + timedelta(days=365)).date()
        worker.police_verification_ref = verification_data.verification_ref
        
        db.commit()
        db.refresh(new_verification)
        
        return {
            "message": "Police verification created",
            "verification_id": new_verification.id,
            "status": "verified"
        }


@router.post("/suspend", response_model=dict)
async def suspend_agent(
    suspend_request: WorkerSuspendRequest,
    current_user: User = Depends(require_police),
    db: Session = Depends(get_db)
):
    """
    Suspend an agent temporarily or permanently
    """
    worker = db.query(Worker).filter(Worker.id == suspend_request.worker_id).first()
    if not worker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found"
        )
    
    worker.status = WorkerStatus.SUSPENDED
    
    # Log incident
    from app.models.incident import Incident, IncidentType, IncidentSeverity
    
    incident = Incident(
        worker_id=suspend_request.worker_id,
        incident_type=IncidentType.OTHER,
        severity=IncidentSeverity.MEDIUM,
        title="Agent Suspended by Police",
        description=suspend_request.reason,
        context={
            "suspended_by": current_user.id,
            "temporary": suspend_request.temporary,
            "suspend_until": suspend_request.suspend_until.isoformat() if suspend_request.suspend_until else None
        },
        reported_by_user_id=current_user.id,
        reported_by_type="police"
    )
    db.add(incident)
    db.commit()
    
    return {
        "message": "Agent suspended successfully",
        "worker_id": suspend_request.worker_id,
        "status": "suspended",
        "reason": suspend_request.reason
    }


@router.post("/incident", response_model=dict)
async def log_incident(
    worker_id: int,
    title: str,
    description: str,
    incident_type: str = "other",
    severity: str = "medium",
    current_user: User = Depends(require_police),
    db: Session = Depends(get_db)
):
    """
    Log an incident for an agent
    """
    from app.models.incident import Incident, IncidentType, IncidentSeverity
    
    worker = db.query(Worker).filter(Worker.id == worker_id).first()
    if not worker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found"
        )
    
    incident = Incident(
        worker_id=worker_id,
        incident_type=IncidentType(incident_type),
        severity=IncidentSeverity(severity),
        title=title,
        description=description,
        reported_by_user_id=current_user.id,
        reported_by_type="police"
    )
    
    db.add(incident)
    
    # Update risk score based on severity
    if severity == "critical":
        worker.risk_score = min(100, worker.risk_score + 20)
    elif severity == "high":
        worker.risk_score = min(100, worker.risk_score + 15)
    elif severity == "medium":
        worker.risk_score = min(100, worker.risk_score + 10)
    else:
        worker.risk_score = min(100, worker.risk_score + 5)
    
    db.commit()
    db.refresh(incident)
    
    return {
        "message": "Incident logged successfully",
        "incident_id": incident.id
    }

