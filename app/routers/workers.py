"""
Worker/Agent routes - worker onboarding and management
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User, UserRole
from app.models.worker import Worker, WorkerProvider, WorkerStatus
from app.schemas.worker import WorkerCreate, WorkerResponse, WorkerDetailResponse, WorkerUpdate
from app.dependencies import get_current_user, require_worker, require_provider, require_admin
from app.utils.agent_id import generate_universal_agent_id
from app.utils.qr import generate_qr_code, generate_qr_data
from app.config import settings

router = APIRouter(prefix="/workers", tags=["workers"])


@router.post("/onboard", response_model=WorkerDetailResponse, status_code=status.HTTP_201_CREATED)
async def onboard_worker(
    worker_data: WorkerCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Onboard a new worker/agent
    Can be called by:
    - Worker themselves (self-onboarding)
    - Provider (onboarding their workers)
    - Admin
    """
    # Check if user already has a worker profile
    if current_user.role == UserRole.WORKER:
        existing_worker = db.query(Worker).filter(Worker.user_id == current_user.id).first()
        if existing_worker:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Worker profile already exists for this user"
            )
    
    # Generate Universal Agent ID
    universal_agent_id = generate_universal_agent_id()
    
    # Generate QR code
    qr_data = generate_qr_data(universal_agent_id, settings.APP_URL)
    qr_code_url = generate_qr_code(qr_data)
    
    # Create worker
    new_worker = Worker(
        user_id=current_user.id if current_user.role == UserRole.WORKER else None,
        universal_agent_id=universal_agent_id,
        name=worker_data.name,
        mobile=worker_data.mobile,
        photo_url=worker_data.photo_url,
        aadhaar_token=worker_data.aadhaar_token,
        address_line1=worker_data.address_line1,
        address_line2=worker_data.address_line2,
        city=worker_data.city,
        state=worker_data.state,
        pincode=worker_data.pincode,
        device_id=worker_data.device_id,
        device_fingerprint=worker_data.device_fingerprint,
        police_verification_ref=worker_data.police_verification_ref,
        qr_code_url=qr_code_url,
        qr_code_data=qr_data,
        status=WorkerStatus.PENDING,
        risk_score=0
    )
    
    db.add(new_worker)
    db.flush()
    
    # Link to providers if provided
    if worker_data.provider_ids:
        from app.models.provider import Provider
        for provider_id in worker_data.provider_ids:
            provider = db.query(Provider).filter(Provider.id == provider_id).first()
            if provider:
                # If current user is provider, verify they own this provider
                if current_user.role == UserRole.PROVIDER:
                    if provider.user_id != current_user.id:
                        continue
                
                worker_provider = WorkerProvider(
                    worker_id=new_worker.id,
                    provider_id=provider_id,
                    is_active=True
                )
                db.add(worker_provider)
    
    db.commit()
    db.refresh(new_worker)
    
    return new_worker


@router.get("/me", response_model=WorkerDetailResponse)
async def get_my_worker_profile(
    current_user: User = Depends(require_worker),
    db: Session = Depends(get_db)
):
    """
    Get current worker's profile
    """
    worker = db.query(Worker).filter(Worker.user_id == current_user.id).first()
    if not worker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Worker profile not found"
        )
    
    # Get provider associations
    worker_providers = db.query(WorkerProvider).filter(
        WorkerProvider.worker_id == worker.id,
        WorkerProvider.is_active == True
    ).all()
    
    providers = []
    for wp in worker_providers:
        from app.models.provider import Provider
        provider = db.query(Provider).filter(Provider.id == wp.provider_id).first()
        if provider:
            providers.append({
                "id": provider.id,
                "company_name": provider.company_name,
                "joined_at": wp.joined_at
            })
    
    worker_dict = {
        "id": worker.id,
        "universal_agent_id": worker.universal_agent_id,
        "name": worker.name,
        "photo_url": worker.photo_url,
        "mobile": worker.mobile,
        "status": worker.status,
        "police_verification_status": worker.police_verification_status,
        "police_verification_expiry": worker.police_verification_expiry,
        "risk_score": worker.risk_score,
        "qr_code_url": worker.qr_code_url,
        "created_at": worker.created_at,
        "last_verified_at": worker.last_verified_at,
        "address_line1": worker.address_line1,
        "address_line2": worker.address_line2,
        "city": worker.city,
        "state": worker.state,
        "pincode": worker.pincode,
        "device_id": worker.device_id,
        "police_verification_ref": worker.police_verification_ref,
        "providers": providers
    }
    
    return worker_dict


@router.put("/me", response_model=WorkerDetailResponse)
async def update_my_worker_profile(
    worker_update: WorkerUpdate,
    current_user: User = Depends(require_worker),
    db: Session = Depends(get_db)
):
    """
    Update current worker's profile
    """
    worker = db.query(Worker).filter(Worker.user_id == current_user.id).first()
    if not worker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Worker profile not found"
        )
    
    if worker_update.name:
        worker.name = worker_update.name
    if worker_update.photo_url:
        worker.photo_url = worker_update.photo_url
    if worker_update.address_line1:
        worker.address_line1 = worker_update.address_line1
    if worker_update.address_line2:
        worker.address_line2 = worker_update.address_line2
    if worker_update.city:
        worker.city = worker_update.city
    if worker_update.state:
        worker.state = worker_update.state
    if worker_update.pincode:
        worker.pincode = worker_update.pincode
    if worker_update.police_verification_ref:
        worker.police_verification_ref = worker_update.police_verification_ref
    
    db.commit()
    db.refresh(worker)
    
    return worker


@router.get("/{worker_id}", response_model=WorkerDetailResponse)
async def get_worker(
    worker_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get worker details (provider, police, admin can access)
    """
    worker = db.query(Worker).filter(Worker.id == worker_id).first()
    if not worker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Worker not found"
        )
    
    # Check access permissions
    if current_user.role == UserRole.CITIZEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Citizens cannot access detailed worker information"
        )
    
    # If provider, check if worker belongs to them
    if current_user.role == UserRole.PROVIDER:
        from app.models.provider import Provider
        provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
        if provider:
            worker_provider = db.query(WorkerProvider).filter(
                WorkerProvider.worker_id == worker_id,
                WorkerProvider.provider_id == provider.id
            ).first()
            if not worker_provider:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Worker not associated with your provider"
                )
    
    # Get provider associations
    worker_providers = db.query(WorkerProvider).filter(
        WorkerProvider.worker_id == worker.id,
        WorkerProvider.is_active == True
    ).all()
    
    providers = []
    for wp in worker_providers:
        from app.models.provider import Provider
        provider = db.query(Provider).filter(Provider.id == wp.provider_id).first()
        if provider:
            providers.append({
                "id": provider.id,
                "company_name": provider.company_name,
                "joined_at": wp.joined_at
            })
    
    worker_dict = {
        "id": worker.id,
        "universal_agent_id": worker.universal_agent_id,
        "name": worker.name,
        "photo_url": worker.photo_url,
        "mobile": worker.mobile,
        "status": worker.status,
        "police_verification_status": worker.police_verification_status,
        "police_verification_expiry": worker.police_verification_expiry,
        "risk_score": worker.risk_score,
        "qr_code_url": worker.qr_code_url,
        "created_at": worker.created_at,
        "last_verified_at": worker.last_verified_at,
        "address_line1": worker.address_line1,
        "address_line2": worker.address_line2,
        "city": worker.city,
        "state": worker.state,
        "pincode": worker.pincode,
        "device_id": worker.device_id,
        "police_verification_ref": worker.police_verification_ref,
        "providers": providers
    }
    
    return worker_dict

