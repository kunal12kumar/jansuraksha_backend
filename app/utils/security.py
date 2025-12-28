"""
Security utilities for password hashing and verification
Advanced security manager with bcrypt and input validation
"""
import bcrypt
import hashlib
import logging
from passlib.context import CryptContext
from app.config import settings

logger = logging.getLogger(__name__)

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Bcrypt rounds (higher = more secure but slower)
BCRYPT_ROUNDS = 12


def get_password_hash(password: str) -> str:
    """
    Hash password with bcrypt.
    Handles 72-byte limit automatically with pre-hashing for long passwords.
    """
    try:
        # Input validation
        if not password or not isinstance(password, str):
            raise ValueError("Password must be a non-empty string")
        
        password = password.strip()
        if len(password) < 6:
            raise ValueError("Password too short")
        
        password_bytes = password.encode('utf-8')
        
        # Handle bcrypt's 72-byte limit with SHA-256 pre-hash
        if len(password_bytes) > 72:
            logger.info(f"Long password detected ({len(password_bytes)} bytes), applying pre-hash")
            password_bytes = hashlib.sha256(password_bytes).hexdigest().encode('utf-8')
        
        # Generate salt and hash
        salt = bcrypt.gensalt(rounds=BCRYPT_ROUNDS)
        hashed = bcrypt.hashpw(password_bytes, salt)
        
        return hashed.decode('utf-8')
        
    except Exception as e:
        logger.error(f"Password hashing failed: {str(e)}", exc_info=True)
        raise ValueError("Failed to hash password")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify password against bcrypt hash.
    Applies same transformations as get_password_hash.
    """
    try:
        if not plain_password or not hashed_password:
            return False
        
        plain_password = plain_password.strip()
        password_bytes = plain_password.encode('utf-8')
        
        # Apply same pre-hashing for long passwords
        if len(password_bytes) > 72:
            password_bytes = hashlib.sha256(password_bytes).hexdigest().encode('utf-8')
        
        # Verify with bcrypt
        return bcrypt.checkpw(password_bytes, hashed_password.encode('utf-8'))
        
    except Exception as e:
        logger.error(f"Password verification failed: {str(e)}")
        return False

