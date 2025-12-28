"""
OTP generation and verification utilities using Redis
"""
import random
import logging
import redis
from app.config import settings
from typing import Optional

logger = logging.getLogger(__name__)

# Redis connection
try:
    redis_client = redis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        db=settings.REDIS_DB,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5
    )
    # Test connection
    redis_client.ping()
    logger.debug("Redis connection established successfully")
except Exception as e:
    logger.warning(f"Redis connection failed: {str(e)}")
    redis_client = None


def generate_otp(length: int = None) -> str:
    """
    Generate a random OTP
    """
    if length is None:
        length = settings.OTP_LENGTH
    return str(random.randint(10**(length-1), 10**length - 1))


def store_otp(mobile: str, otp: str, purpose: str, expire_minutes: int = None) -> bool:
    """
    Store OTP in Redis with expiry
    """
    if redis_client is None:
        logger.error("Redis client not available. Cannot store OTP.")
        return False
    
    if expire_minutes is None:
        expire_minutes = settings.OTP_EXPIRE_MINUTES
    
    key = f"otp:{purpose}:{mobile}"
    try:
        redis_client.setex(key, expire_minutes * 60, otp)
        logger.debug(f"OTP stored for {purpose}: {mobile[:3]}***")
        return True
    except Exception as e:
        logger.error(f"Error storing OTP: {e}")
        return False


def verify_otp(mobile: str, otp: str, purpose: str) -> bool:
    """
    Verify OTP from Redis
    """
    if redis_client is None:
        logger.error("Redis client not available. Cannot verify OTP.")
        return False
    
    key = f"otp:{purpose}:{mobile}"
    try:
        stored_otp = redis_client.get(key)
        if stored_otp and stored_otp == otp:
            # Delete OTP after successful verification
            redis_client.delete(key)
            logger.debug(f"OTP verified successfully for {purpose}: {mobile[:3]}***")
            return True
        logger.warning(f"OTP verification failed for {purpose}: {mobile[:3]}***")
        return False
    except Exception as e:
        logger.error(f"Error verifying OTP: {e}")
        return False


def delete_otp(mobile: str, purpose: str) -> None:
    """
    Delete OTP from Redis
    """
    key = f"otp:{purpose}:{mobile}"
    try:
        redis_client.delete(key)
    except Exception as e:
        print(f"Error deleting OTP: {e}")

