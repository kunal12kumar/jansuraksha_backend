"""
Provider routes - provider registration and management
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.database import get_db
from app.models.user import User, UserRole
from app.models.provider import Provider
from app.schemas.provider import ProviderCreate, ProviderResponse, ProviderUpdate
from app.dependencies import get_current_user, require_provider, require_admin
import secrets
from datetime import datetime

router = APIRouter(prefix="/providers", tags=["providers"])


@router.post("/register", response_model=ProviderResponse, status_code=status.HTTP_201_CREATED)
async def register_provider(
    provider_data: ProviderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Register a new provider (must be authenticated as provider role)
    """
    # Check if user already has a provider profile
    existing_provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if existing_provider:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provider profile already exists for this user"
        )
    
    # Check if user role is provider
    if current_user.role != UserRole.PROVIDER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only users with provider role can register as provider"
        )
    
    # Generate API key
    api_key = f"js_{secrets.token_urlsafe(32)}"
    api_secret = secrets.token_urlsafe(64)
    
    # Create provider
    new_provider = Provider(
        user_id=current_user.id,
        company_name=provider_data.company_name,
        registration_number=provider_data.registration_number,
        gstin=provider_data.gstin,
        contact_email=provider_data.contact_email,
        contact_phone=provider_data.contact_phone,
        address=provider_data.address,
        compliance_documents=provider_data.compliance_documents,
        api_key=api_key,
        api_secret=api_secret,
        is_approved=False,  # Requires admin approval
        is_active=True
    )
    
    db.add(new_provider)
    db.commit()
    db.refresh(new_provider)
    
    return new_provider


@router.get("/me", response_model=ProviderResponse)
async def get_my_provider_profile(
    current_user: User = Depends(require_provider),
    db: Session = Depends(get_db)
):
    """
    Get current user's provider profile
    """
    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider profile not found"
        )
    return provider


@router.put("/me", response_model=ProviderResponse)
async def update_my_provider_profile(
    provider_update: ProviderUpdate,
    current_user: User = Depends(require_provider),
    db: Session = Depends(get_db)
):
    """
    Update current user's provider profile
    """
    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider profile not found"
        )
    
    if provider_update.company_name:
        provider.company_name = provider_update.company_name
    if provider_update.contact_email:
        provider.contact_email = provider_update.contact_email
    if provider_update.contact_phone:
        provider.contact_phone = provider_update.contact_phone
    if provider_update.address:
        provider.address = provider_update.address
    if provider_update.compliance_documents:
        provider.compliance_documents = provider_update.compliance_documents
    
    db.commit()
    db.refresh(provider)
    return provider


@router.get("/workers", response_model=list)
async def get_my_workers(
    current_user: User = Depends(require_provider),
    db: Session = Depends(get_db)
):
    """
    Get all workers associated with this provider
    """
    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider profile not found"
        )
    
    from app.models.worker import WorkerProvider, Worker
    
    worker_providers = db.query(WorkerProvider).filter(
        and_(
            WorkerProvider.provider_id == provider.id,
            WorkerProvider.is_active == True
        )
    ).all()
    
    workers = []
    for wp in worker_providers:
        worker = db.query(Worker).filter(Worker.id == wp.worker_id).first()
        if worker:
            workers.append({
                "id": worker.id,
                "universal_agent_id": worker.universal_agent_id,
                "name": worker.name,
                "mobile": worker.mobile,
                "status": worker.status.value,
                "risk_score": worker.risk_score,
                "police_verification_status": worker.police_verification_status,
                "police_verification_expiry": worker.police_verification_expiry,
                "joined_at": wp.joined_at
            })
    
    return workers


@router.post("/workers/{worker_id}/suspend")
async def suspend_worker(
    worker_id: int,
    current_user: User = Depends(require_provider),
    db: Session = Depends(get_db)
):
    """
    Suspend a worker (provider can suspend their own workers)
    """
    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider profile not found"
        )
    
    from app.models.worker import Worker, WorkerProvider
    
    # Check if worker belongs to this provider
    worker_provider = db.query(WorkerProvider).filter(
        and_(
            WorkerProvider.worker_id == worker_id,
            WorkerProvider.provider_id == provider.id
        )
    ).first()
    
    if not worker_provider:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Worker not found or not associated with this provider"
        )
    
    worker = db.query(Worker).filter(Worker.id == worker_id).first()
    if not worker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Worker not found"
        )
    
    from app.models.worker import WorkerStatus
    worker.status = WorkerStatus.SUSPENDED
    db.commit()
    
    return {
        "message": "Worker suspended successfully",
        "worker_id": worker_id,
        "status": worker.status.value
    }


@router.get("/", response_model=list[ProviderResponse])
async def list_providers(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    List all providers (admin only)
    """
    providers = db.query(Provider).all()
    return providers


@router.post("/{provider_id}/approve")
async def approve_provider(
    provider_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Approve a provider (admin only)
    """
    provider = db.query(Provider).filter(Provider.id == provider_id).first()
    if not provider:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider not found"
        )
    
    provider.is_approved = True
    provider.approved_by = current_user.id
    provider.approved_at = datetime.utcnow()
    
    db.commit()
    db.refresh(provider)
    
    return {
        "message": "Provider approved successfully",
        "provider_id": provider_id
    }

