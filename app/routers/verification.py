"""
Verification routes - citizen verification flow and AePS safety checkpoint
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.database import get_db
from app.models.user import User
from app.models.worker import Worker, WorkerStatus
from app.models.verification import VerificationLog
from app.schemas.verification import VerificationRequest, VerificationResponse
from app.dependencies import get_current_user
from datetime import datetime

router = APIRouter(prefix="/verify", tags=["verification"])


@router.post("/agent", response_model=VerificationResponse)
async def verify_agent(
    request: VerificationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Verify an agent/worker by QR code, Universal Agent ID, or mobile number
    This is the main citizen verification endpoint
    """
    worker = None
    
    # Find worker by different methods
    if request.worker_id:
        worker = db.query(Worker).filter(Worker.id == request.worker_id).first()
    elif request.universal_agent_id:
        worker = db.query(Worker).filter(Worker.universal_agent_id == request.universal_agent_id).first()
    elif request.mobile:
        worker = db.query(Worker).filter(Worker.mobile == request.mobile).first()
    elif request.qr_data:
        # Parse QR data (format: JANSURAKSHA:JS-YYYYMMDD-XXXXXX or URL with agent_id)
        if "agent_id=" in request.qr_data:
            agent_id = request.qr_data.split("agent_id=")[1].split("&")[0]
            worker = db.query(Worker).filter(Worker.universal_agent_id == agent_id).first()
        elif "JANSURAKSHA:" in request.qr_data:
            agent_id = request.qr_data.split("JANSURAKSHA:")[1]
            worker = db.query(Worker).filter(Worker.universal_agent_id == agent_id).first()
    
    if not worker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found"
        )
    
    # Determine verification result and status color
    verified = False
    status_text = "unknown"
    status_color = "gray"
    message = ""
    
    if worker.status == WorkerStatus.ACTIVE:
        if worker.risk_score < 30:
            verified = True
            status_text = "verified"
            status_color = "green"
            message = "Agent is verified and safe"
        elif worker.risk_score < 70:
            verified = True
            status_text = "caution"
            status_color = "yellow"
            message = "Agent verified but exercise caution"
        else:
            verified = False
            status_text = "high_risk"
            status_color = "red"
            message = "Agent has high risk score - not recommended"
    elif worker.status == WorkerStatus.SUSPENDED:
        verified = False
        status_text = "suspended"
        status_color = "red"
        message = "Agent is currently suspended"
    elif worker.status == WorkerStatus.BLACKLISTED:
        verified = False
        status_text = "blacklisted"
        status_color = "red"
        message = "Agent is blacklisted - do not proceed"
    else:
        verified = False
        status_text = "pending"
        status_color = "yellow"
        message = "Agent verification is pending"
    
    # Get provider information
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
    
    # Log verification request
    verification_log = VerificationLog(
        worker_id=worker.id,
        verifier_type="citizen",
        verifier_user_id=current_user.id if current_user else None,
        verifier_mobile=current_user.mobile if current_user else None,
        verification_method=request.verification_method,
        verification_result=status_text,
        risk_score_at_time=worker.risk_score,
        location_lat=request.location_lat,
        location_lng=request.location_lng,
        meta_data={
            "universal_agent_id": worker.universal_agent_id,
            "worker_status": worker.status.value
        }
    )
    db.add(verification_log)
    
    # Update worker's last verified timestamp
    worker.last_verified_at = datetime.utcnow()
    
    db.commit()
    
    return VerificationResponse(
        verified=verified,
        worker_id=worker.id,
        universal_agent_id=worker.universal_agent_id,
        name=worker.name,
        photo_url=worker.photo_url,
        status=status_text,
        status_color=status_color,
        risk_score=worker.risk_score,
        police_verification_status=worker.police_verification_status,
        police_verification_expiry=worker.police_verification_expiry,
        providers=providers,
        message=message,
        timestamp=datetime.utcnow()
    )


@router.post("/aeps/intent", response_model=dict)
async def verify_aeps_intent(
    transaction_type: str,
    amount: float,
    agent_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    AePS Safety Checkpoint - Customer Intent Verification
    Lock transaction type before biometric authentication
    """
    # Find worker
    worker = db.query(Worker).filter(Worker.universal_agent_id == agent_id).first()
    if not worker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found"
        )
    
    # Check if agent is safe
    if worker.status != WorkerStatus.ACTIVE or worker.risk_score >= 70:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Agent is not authorized for transactions"
        )
    
    # Store transaction intent in Redis (to verify after biometric)
    from app.utils.otp import redis_client
    import json
    
    intent_key = f"aeps_intent:{current_user.id}:{agent_id}"
    intent_data = {
        "transaction_type": transaction_type,
        "amount": amount,
        "agent_id": agent_id,
        "customer_id": current_user.id,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    # Store for 10 minutes
    redis_client.setex(intent_key, 600, json.dumps(intent_data))
    
    # Log incident placeholder for audio confirmation
    from app.models.incident import Incident, IncidentType, IncidentSeverity
    
    # In production, this would trigger audio confirmation
    # For now, just log the intent
    
    return {
        "message": "Transaction intent locked",
        "transaction_type": transaction_type,
        "amount": amount,
        "agent_id": agent_id,
        "intent_key": intent_key,
        "audio_confirmation_required": True  # Placeholder
    }


@router.post("/aeps/confirm", response_model=dict)
async def confirm_aeps_transaction(
    intent_key: str,
    actual_transaction_type: str,
    actual_amount: float,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Verify transaction matches intent after biometric authentication
    Detect transaction mismatch
    """
    from app.utils.otp import redis_client
    import json
    
    # Retrieve intent
    intent_data_str = redis_client.get(intent_key)
    if not intent_data_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transaction intent expired or not found"
        )
    
    intent_data = json.loads(intent_data_str)
    
    # Check for mismatch
    mismatch = False
    mismatch_details = []
    
    if intent_data["transaction_type"] != actual_transaction_type:
        mismatch = True
        mismatch_details.append(f"Transaction type mismatch: expected {intent_data['transaction_type']}, got {actual_transaction_type}")
    
    if abs(float(intent_data["amount"]) - actual_amount) > 0.01:  # Allow small floating point differences
        mismatch = True
        mismatch_details.append(f"Amount mismatch: expected {intent_data['amount']}, got {actual_amount}")
    
    # Log incident if mismatch detected
    if mismatch:
        from app.models.incident import Incident, IncidentType, IncidentSeverity
        
        incident = Incident(
            worker_id=None,  # Will be set from agent_id if needed
            incident_type=IncidentType.TRANSACTION_MISMATCH,
            severity=IncidentSeverity.HIGH,
            title="AePS Transaction Mismatch Detected",
            description=f"Transaction mismatch detected: {', '.join(mismatch_details)}",
            context={
                "intent": intent_data,
                "actual": {
                    "transaction_type": actual_transaction_type,
                    "amount": actual_amount
                }
            },
            reported_by_user_id=current_user.id,
            reported_by_type="system"
        )
        db.add(incident)
        db.commit()
        
        # Find worker and update risk score
        worker = db.query(Worker).filter(Worker.universal_agent_id == intent_data["agent_id"]).first()
        if worker:
            worker.risk_score = min(100, worker.risk_score + 10)  # Increase risk score
            db.commit()
    
    # Delete intent after verification
    redis_client.delete(intent_key)
    
    return {
        "verified": not mismatch,
        "mismatch_detected": mismatch,
        "mismatch_details": mismatch_details if mismatch else None,
        "message": "Transaction mismatch detected - fraud attempt logged" if mismatch else "Transaction verified successfully"
    }

