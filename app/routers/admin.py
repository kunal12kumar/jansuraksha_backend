"""
Admin routes - system administration and monitoring
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from app.database import get_db
from app.models.user import User, UserRole
from app.models.provider import Provider
from app.models.worker import Worker, WorkerStatus
from app.models.verification import VerificationLog
from app.models.incident import Incident
from app.dependencies import require_admin
from datetime import datetime, timedelta
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/admin", tags=["admin"])


class WorkerStatusUpdate(BaseModel):
    worker_id: int
    status: str
    reason: Optional[str] = None


@router.get("/dashboard", response_model=dict)
async def get_admin_dashboard(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Get admin dashboard statistics
    """
    # User statistics
    total_users = db.query(func.count(User.id)).scalar()
    users_by_role = db.query(User.role, func.count(User.id)).group_by(User.role).all()
    
    # Provider statistics
    total_providers = db.query(func.count(Provider.id)).scalar()
    approved_providers = db.query(func.count(Provider.id)).filter(Provider.is_approved == True).scalar()
    pending_providers = db.query(func.count(Provider.id)).filter(Provider.is_approved == False).scalar()
    
    # Worker statistics
    total_workers = db.query(func.count(Worker.id)).scalar()
    active_workers = db.query(func.count(Worker.id)).filter(Worker.status == WorkerStatus.ACTIVE).scalar()
    suspended_workers = db.query(func.count(Worker.id)).filter(Worker.status == WorkerStatus.SUSPENDED).scalar()
    blacklisted_workers = db.query(func.count(Worker.id)).filter(Worker.status == WorkerStatus.BLACKLISTED).scalar()
    
    # Verification statistics (last 24 hours)
    yesterday = datetime.utcnow() - timedelta(days=1)
    recent_verifications = db.query(func.count(VerificationLog.id)).filter(
        VerificationLog.created_at >= yesterday
    ).scalar()
    
    # Incident statistics
    total_incidents = db.query(func.count(Incident.id)).scalar()
    unresolved_incidents = db.query(func.count(Incident.id)).filter(Incident.is_resolved == False).scalar()
    critical_incidents = db.query(func.count(Incident.id)).filter(
        Incident.severity == "critical",
        Incident.is_resolved == False
    ).scalar()
    
    # High risk workers
    high_risk_workers = db.query(func.count(Worker.id)).filter(Worker.risk_score >= 70).scalar()
    
    return {
        "users": {
            "total": total_users,
            "by_role": {role.value: count for role, count in users_by_role}
        },
        "providers": {
            "total": total_providers,
            "approved": approved_providers,
            "pending": pending_providers
        },
        "workers": {
            "total": total_workers,
            "active": active_workers,
            "suspended": suspended_workers,
            "blacklisted": blacklisted_workers,
            "high_risk": high_risk_workers
        },
        "verifications": {
            "last_24h": recent_verifications
        },
        "incidents": {
            "total": total_incidents,
            "unresolved": unresolved_incidents,
            "critical": critical_incidents
        }
    }


@router.get("/users", response_model=list)
async def list_all_users(
    skip: int = 0,
    limit: int = 100,
    role: Optional[str] = None,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    List all users with filtering
    """
    query = db.query(User)
    
    if role:
        query = query.filter(User.role == UserRole(role))
    
    users = query.offset(skip).limit(limit).all()
    
    return [
        {
            "id": u.id,
            "email": u.email,
            "mobile": u.mobile,
            "full_name": u.full_name,
            "role": u.role.value,
            "is_active": u.is_active,
            "is_suspended": u.is_suspended,
            "created_at": u.created_at,
            "last_login": u.last_login
        } for u in users
    ]


@router.post("/users/{user_id}/suspend")
async def suspend_user(
    user_id: int,
    reason: Optional[str] = None,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Suspend a user
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    user.is_suspended = True
    db.commit()
    
    return {
        "message": "User suspended successfully",
        "user_id": user_id
    }


@router.post("/users/{user_id}/activate")
async def activate_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Activate a user (remove suspension)
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    user.is_suspended = False
    user.is_active = True
    db.commit()
    
    return {
        "message": "User activated successfully",
        "user_id": user_id
    }


@router.post("/workers/status", response_model=dict)
async def update_worker_status(
    status_update: WorkerStatusUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Update worker status (admin override)
    """
    worker = db.query(Worker).filter(Worker.id == status_update.worker_id).first()
    if not worker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Worker not found"
        )
    
    try:
        worker.status = WorkerStatus(status_update.status)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid status"
        )
    
    # Log incident if reason provided
    if status_update.reason:
        from app.models.incident import Incident, IncidentType, IncidentSeverity
        
        incident = Incident(
            worker_id=status_update.worker_id,
            incident_type=IncidentType.OTHER,
            severity=IncidentSeverity.MEDIUM,
            title=f"Status changed to {status_update.status} by Admin",
            description=status_update.reason,
            reported_by_user_id=current_user.id,
            reported_by_type="admin"
        )
        db.add(incident)
    
    db.commit()
    
    return {
        "message": "Worker status updated",
        "worker_id": status_update.worker_id,
        "status": status_update.status
    }


@router.get("/audit-logs", response_model=list)
async def get_audit_logs(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Get audit logs (verification logs, incidents, etc.)
    """
    # Get recent verification logs
    verifications = db.query(VerificationLog).order_by(
        desc(VerificationLog.created_at)
    ).offset(skip).limit(limit).all()
    
    # Get recent incidents
    incidents = db.query(Incident).order_by(
        desc(Incident.created_at)
    ).offset(skip).limit(limit).all()
    
    logs = []
    
    for v in verifications:
        logs.append({
            "type": "verification",
            "id": v.id,
            "worker_id": v.worker_id,
            "verifier_type": v.verifier_type,
            "verification_method": v.verification_method,
            "result": v.verification_result,
            "timestamp": v.created_at
        })
    
    for i in incidents:
        logs.append({
            "type": "incident",
            "id": i.id,
            "worker_id": i.worker_id,
            "incident_type": i.incident_type.value,
            "severity": i.severity.value,
            "title": i.title,
            "timestamp": i.created_at
        })
    
    # Sort by timestamp
    logs.sort(key=lambda x: x["timestamp"], reverse=True)
    
    return logs[:limit]

