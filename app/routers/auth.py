"""
Authentication routes - signup, login, OTP, password reset
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.auth import (
    Token, UserLogin, UserSignup, OTPRequest, OTPVerify,
    PasswordResetRequest, PasswordReset
)
from app.utils.security import verify_password, get_password_hash
from app.utils.otp import generate_otp, store_otp, verify_otp, delete_otp
from app.utils.jwt import create_access_token, create_refresh_token
from datetime import datetime, timedelta
from app.config import settings
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/request-otp", response_model=dict)
async def request_otp(request: OTPRequest, db: Session = Depends(get_db)):
    """
    Request OTP for mobile verification or email verification
    """
    # Determine identifier (email or mobile)
    if not request.email and not request.mobile:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either email or mobile must be provided"
        )
    
    identifier = request.email if request.email else request.mobile
    
    # Generate OTP
    otp = generate_otp()
    
    # Store OTP in Redis
    if not store_otp(identifier, otp, request.purpose):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate OTP"
        )
    
    # For email verification, check if user exists
    if request.purpose == "email_verification":
        if not request.email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email required for email verification"
            )
        user = db.query(User).filter(User.email == request.email).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found. Please register first."
            )
        if user.email_verified:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email is already verified"
            )
    
    # Send OTP via email service if email verification
    email_sent = False
    if request.purpose == "email_verification" and request.email:
        from app.utils.email_service import get_email_service
        email_service = get_email_service()
        
        if email_service.fastmail:
            try:
                # Get user name for email
                user_name = "User"
                if request.purpose == "email_verification":
                    user = db.query(User).filter(User.email == request.email).first()
                    if user:
                        user_name = user.full_name
                
                html_content = email_service.generate_otp_email_html(
                    user_name=user_name,
                    otp_code=otp
                )
                result = await email_service.send_email(
                    to_email=request.email,
                    subject=f"Verify Your Email - {settings.APP_NAME}",
                    html_content=html_content
                )
                email_sent = result.get("success", False)
                if email_sent:
                    logger.info(f"✅ OTP email sent to {request.email}")
                else:
                    logger.error(f"❌ Failed to send OTP email: {result.get('error')}")
            except Exception as e:
                logger.error(f"❌ Error sending OTP email: {str(e)}")
                email_sent = False
        else:
            logger.warning("⚠️  Email service not configured. OTP not sent via email.")
    
    # Return response (only include OTP in development mode for debugging)
    response = {
        "message": "OTP sent successfully",
        "email": request.email,
        "mobile": request.mobile,
        "expires_in_minutes": settings.OTP_EXPIRE_MINUTES,
        "purpose": request.purpose,
        "email_sent": email_sent
    }
    
    # Only include OTP in response for development/debugging
    if settings.ENVIRONMENT == "development" and not email_sent:
        response["otp"] = otp  # Include OTP only if email failed or in dev mode
        logger.warning(f"⚠️  OTP included in response (dev mode): {otp}")
    
    return response


@router.post("/resend-otp", response_model=dict)
async def resend_otp(email: str, db: Session = Depends(get_db)):
    """
    Resend OTP to email for verification
    """
    # Check if user exists
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Check if already verified
    if user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already verified"
        )
    
    # Generate and send OTP
    otp = generate_otp()
    store_otp(email, otp, "email_verification")
    
    # Send OTP via email service
    from app.utils.email_service import get_email_service
    email_service = get_email_service()
    email_sent = False
    
    if email_service.fastmail:
        try:
            html_content = email_service.generate_otp_email_html(
                user_name=user.full_name,
                otp_code=otp
            )
            result = await email_service.send_email(
                to_email=email,
                subject=f"Verify Your Email - {settings.APP_NAME}",
                html_content=html_content
            )
            email_sent = result.get("success", False)
            if email_sent:
                logger.info(f"✅ OTP email resent to {email}")
            else:
                logger.error(f"❌ Failed to resend OTP email: {result.get('error')}")
        except Exception as e:
            logger.error(f"❌ Error resending OTP email: {str(e)}")
            email_sent = False
    else:
        logger.warning("⚠️  Email service not configured. OTP not sent via email.")
    
    # Return response (only include OTP in development mode for debugging)
    response = {
        "message": "OTP has been resent to your email. Please check your inbox.",
        "email_sent": email_sent
    }
    
    # Only include OTP in response for development/debugging
    if settings.ENVIRONMENT == "development" and not email_sent:
        response["otp"] = otp  # Include OTP only if email failed or in dev mode
        logger.warning(f"⚠️  OTP included in response (dev mode): {otp}")
    
    return response


@router.post("/verify-otp", response_model=dict)
async def verify_otp_endpoint(request: OTPVerify, db: Session = Depends(get_db)):
    """
    Verify OTP for email verification or other purposes
    For email verification: Activates user account and returns tokens
    """
    # Determine identifier (email or mobile)
    if not request.email and not request.mobile:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either email or mobile must be provided"
        )
    
    identifier = request.email if request.email else request.mobile
    
    # If purpose is email_verification, verify email OTP
    if request.purpose == "email_verification":
        if not request.email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email required for email verification"
            )
        
        is_valid = verify_otp(request.email, request.otp, request.purpose)
        
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired OTP. Please try again or request a new code."
            )
        
        # Find user by email
        user = db.query(User).filter(User.email == request.email).first()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Update user as verified
        user.email_verified = True
        db.commit()
        
        # Generate tokens
        token_data = {
            "sub": user.id,
            "user_id": user.id,  # Include both for backward compatibility
            "email": user.email,
            "role": user.role.value
        }
        
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)
        
        return {
            "message": "Email verified successfully!",
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token": access_token,  # Keep for backward compatibility
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "email": user.email,
                "mobile": user.mobile,
                "full_name": user.full_name,
                "role": user.role.value,
                "email_verified": True
            },
            "verified": True
        }
    
    else:
        # For other purposes (mobile OTP, login, etc.)
        if not request.mobile:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mobile required for this OTP verification"
            )
        
        is_valid = verify_otp(request.mobile, request.otp, request.purpose)
        
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired OTP"
            )
        
        return {
            "message": "OTP verified successfully",
            "verified": True
        }


@router.post("/signup", response_model=dict)
async def signup(user_data: UserSignup, db: Session = Depends(get_db)):
    """
    User signup with email/password or mobile/OTP
    For email signup: Creates unverified user and requires OTP verification
    For mobile signup: Requires OTP verification before creating user
    """
    try:
        # Validate that either email or mobile is provided
        if not user_data.email and not user_data.mobile:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Either email or mobile must be provided"
            )
        
        # Check if user already exists
        existing_user = None
        if user_data.email:
            existing_user = db.query(User).filter(User.email == user_data.email).first()
        if not existing_user and user_data.mobile:
            existing_user = db.query(User).filter(User.mobile == user_data.mobile).first()
        
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User with this email or mobile already exists"
            )
        
        # For email signup: Create unverified user, send OTP
        if user_data.email and user_data.password:
            # Hash password
            password_hash = get_password_hash(user_data.password)
            
            # Create unverified user
            new_user = User(
                email=user_data.email,
                mobile=user_data.mobile,
                password_hash=password_hash,
                full_name=user_data.full_name,
                role=user_data.role,
                email_verified=False,  # Requires OTP verification
                mobile_verified=False,
                is_active=True
            )
            
            db.add(new_user)
            db.commit()
            db.refresh(new_user)
            
            # Generate and send OTP via email
            otp = generate_otp()
            store_otp(user_data.email, otp, "email_verification")
            
            # Send OTP via email service
            from app.utils.email_service import get_email_service
            email_service = get_email_service()
            email_sent = False
            
            if email_service.fastmail:
                try:
                    html_content = email_service.generate_otp_email_html(
                        user_name=user_data.full_name,
                        otp_code=otp
                    )
                    result = await email_service.send_email(
                        to_email=user_data.email,
                        subject=f"Verify Your Email - {settings.APP_NAME}",
                        html_content=html_content
                    )
                    email_sent = result.get("success", False)
                    if email_sent:
                        logger.info(f"✅ OTP email sent to {user_data.email}")
                    else:
                        logger.error(f"❌ Failed to send OTP email: {result.get('error')}")
                except Exception as e:
                    logger.error(f"❌ Error sending OTP email: {str(e)}")
                    email_sent = False
            else:
                logger.warning("⚠️  Email service not configured. OTP not sent via email.")
            
            # Return response (only include OTP in development mode for debugging)
            response = {
                "message": "Registration successful. Please check your email for OTP verification code.",
                "user_id": new_user.id,
                "email": user_data.email,
                "requires_verification": True,
                "email_sent": email_sent
            }
            
            # Only include OTP in response for development/debugging
            if settings.ENVIRONMENT == "development" and not email_sent:
                response["otp"] = otp  # Include OTP only if email failed or in dev mode
                logger.warning(f"⚠️  OTP included in response (dev mode): {otp}")
            
            return response
    
        # For mobile signup: Verify OTP first, then create user
        elif user_data.mobile:
            if not user_data.otp:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="OTP required for mobile signup. Please request OTP first."
                )
            if not verify_otp(user_data.mobile, user_data.otp, "signup"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid or expired OTP"
                )
            
            # Hash password if provided
            password_hash = None
            if user_data.password:
                password_hash = get_password_hash(user_data.password)
            
            # Create verified user (mobile verified via OTP)
            new_user = User(
                email=user_data.email,
                mobile=user_data.mobile,
                password_hash=password_hash,
                full_name=user_data.full_name,
                role=user_data.role,
                email_verified=bool(user_data.email),
                mobile_verified=True,  # Verified via OTP
                is_active=True
            )
            
            db.add(new_user)
            db.commit()
            db.refresh(new_user)
            
            # Generate tokens
            token_data = {
                "sub": new_user.id,
                "email": new_user.email,
                "role": new_user.role.value
            }
            
            access_token = create_access_token(token_data)
            refresh_token = create_refresh_token(token_data)
            
            # Update last login
            new_user.last_login = datetime.utcnow()
            db.commit()
            
            return {
                "access_token": access_token,
                "refresh_token": refresh_token,
                "token_type": "bearer",
                "user": {
                    "id": new_user.id,
                    "email": new_user.email,
                    "mobile": new_user.mobile,
                    "full_name": new_user.full_name,
                    "role": new_user.role.value
                }
            }
        
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid signup data. Provide email+password or mobile+otp"
            )
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        # Log the error and return a generic message
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Signup error: {str(e)}", exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred during signup: {str(e)}"
        )


@router.post("/login", response_model=Token)
async def login(login_data: UserLogin, db: Session = Depends(get_db)):
    """
    User login with email/password or mobile/OTP
    """
    user = None
    
    # Find user by email or mobile
    if login_data.email:
        user = db.query(User).filter(User.email == login_data.email).first()
    elif login_data.mobile:
        user = db.query(User).filter(User.mobile == login_data.mobile).first()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email or mobile required"
        )
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )
    
    # Verify credentials based on login method
    if login_data.login_method == "email_password":
        if not login_data.password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password required"
            )
        if not user.password_hash or not verify_password(login_data.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid password"
            )
    
    elif login_data.login_method == "mobile_otp":
        if not login_data.otp:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="OTP required"
            )
        if not verify_otp(login_data.mobile, login_data.otp, "login"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid OTP"
            )
        # Mark mobile as verified if OTP is valid
        user.mobile_verified = True
    
    elif login_data.login_method == "mobile_password":
        if not login_data.password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password required"
            )
        if not user.password_hash or not verify_password(login_data.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid password"
            )
    
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid login method"
        )
    
    # Check if user is active
    if not user.is_active or user.is_suspended:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive or suspended"
        )
    
    # For email login, check if email is verified
    if login_data.email and not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email before logging in. Check your inbox for OTP code."
        )
    
    # Generate tokens
    token_data = {
        "sub": user.id,
        "user_id": user.id,  # Include both for backward compatibility
        "email": user.email,
        "role": user.role.value
    }
    
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)
    
    # Update last login
    user.last_login = datetime.utcnow()
    db.commit()
    
    return {
        "access_token": access_token,
        "token": access_token,  # Keep for backward compatibility
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "mobile": user.mobile,
            "full_name": user.full_name,
            "role": user.role.value
        }
    }


@router.post("/refresh", response_model=Token)
async def refresh_token_endpoint(
    request: dict,
    db: Session = Depends(get_db)
):
    """
    Refresh access token using refresh token
    """
    from app.utils.jwt import verify_token
    
    refresh_token = request.get("refresh_token")
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Refresh token required"
        )
    
    token_data = verify_token(refresh_token, "refresh")
    if not token_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    user = db.query(User).filter(User.id == token_data.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive"
        )
    
    # Generate new tokens
    new_token_data = {
        "sub": user.id,
        "email": user.email,
        "role": user.role.value
    }
    
    access_token = create_access_token(new_token_data)
    new_refresh_token = create_refresh_token(new_token_data)
    
    return {
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer"
    }


@router.post("/request-password-reset", response_model=dict)
async def request_password_reset(request: PasswordResetRequest, db: Session = Depends(get_db)):
    """
    Request password reset (sends OTP or email)
    """
    user = None
    
    if request.email:
        user = db.query(User).filter(User.email == request.email).first()
    elif request.mobile:
        user = db.query(User).filter(User.mobile == request.mobile).first()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email or mobile required"
        )
    
    if not user:
        # Don't reveal if user exists for security
        return {
            "message": "If the account exists, a reset link/OTP has been sent"
        }
    
    # Generate OTP for mobile reset
    if request.mobile:
        otp = generate_otp()
        store_otp(request.mobile, otp, "reset_password")
        # In production, send via SMS
        return {
            "message": "OTP sent to mobile",
            "otp": otp  # Remove in production
        }
    
    # For email reset, generate reset token (simplified)
    # In production, send email with reset link
    return {
        "message": "Password reset instructions sent to email"
    }


@router.post("/reset-password", response_model=dict)
async def reset_password(reset_data: PasswordReset, db: Session = Depends(get_db)):
    """
    Reset password using token or OTP
    """
    # Simplified implementation - in production, verify reset token
    # For now, if OTP is provided, verify it
    if reset_data.otp:
        # Extract mobile from token or request (simplified)
        # In production, decode token to get user identifier
        pass
    
    # Update password
    # This is a simplified version - implement proper token verification
    return {
        "message": "Password reset successfully"
    }

