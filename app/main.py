"""
FastAPI application main file
"""
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import auth, users, providers, workers, verification, police, admin
from app.database import engine, Base, get_db
from app.config import settings

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Jan Suraksha - National Last-Mile Trust & Verification Platform",
    description="Real-time verification and monitoring platform for delivery workers and AePS agents",
    version="1.0.0"
)

# Startup event - Check database connection
@app.on_event("startup")
async def startup_event():
    """Log startup information and verify connections"""
    logger.info("=" * 60)
    logger.info("🚀 Starting Jan Suraksha Backend Server")
    logger.info("=" * 60)
    
    # Log application configuration
    logger.info(f"📋 Application: {settings.APP_NAME}")
    logger.info(f"🌍 Environment: {settings.ENVIRONMENT}")
    logger.info(f"🔗 API URL: {settings.API_URL}")
    logger.info(f"🌐 App URL: {settings.APP_URL}")
    
    # Test database connection
    try:
        logger.info("🔌 Testing database connection...")
        from sqlalchemy import text
        db = next(get_db())
        db.execute(text("SELECT 1"))
        db.close()
        # Mask password in database URL for logging
        db_url_display = settings.DATABASE_URL
        if '@' in db_url_display:
            # Mask password: postgresql://user:password@host -> postgresql://user:***@host
            parts = db_url_display.split('@')
            if '://' in parts[0]:
                user_pass = parts[0].split('://')[1]
                if ':' in user_pass:
                    user = user_pass.split(':')[0]
                    db_url_display = db_url_display.split('://')[0] + f"://{user}:***@{parts[1]}"
        logger.info("✅ Database connection successful")
        logger.info(f"   Database: {db_url_display}")
    except Exception as e:
        logger.error(f"❌ Database connection failed: {str(e)}")
        raise
    
    # Test Redis connection
    try:
        logger.info("🔌 Testing Redis connection...")
        from app.utils.otp import redis_client
        redis_client.ping()
        logger.info("✅ Redis connection successful")
        logger.info(f"   Redis Host: {settings.REDIS_HOST}:{settings.REDIS_PORT}")
    except Exception as e:
        logger.warning(f"⚠️  Redis connection failed: {str(e)}")
        logger.warning("   OTP functionality may not work properly")
    
    # Log CORS configuration
    if settings.ENVIRONMENT == "development":
        logger.info("🌐 CORS: Allowing localhost origins (development mode)")
    else:
        cors_origins = settings.CORS_ORIGINS.split(",") if settings.CORS_ORIGINS else ["http://localhost:3000"]
        logger.info(f"🌐 CORS: Allowing origins: {', '.join(cors_origins)}")
    
    # Log JWT configuration
    logger.info(f"🔐 JWT Algorithm: {settings.ALGORITHM}")
    logger.info(f"   Access Token Expiry: {settings.ACCESS_TOKEN_EXPIRE_MINUTES} minutes")
    logger.info(f"   Refresh Token Expiry: {settings.REFRESH_TOKEN_EXPIRE_DAYS} days")
    
    # Log OTP configuration
    logger.info(f"📱 OTP Length: {settings.OTP_LENGTH} digits")
    logger.info(f"   OTP Expiry: {settings.OTP_EXPIRE_MINUTES} minutes")
    
    # Create database tables
    try:
        logger.info("📊 Creating database tables...")
        Base.metadata.create_all(bind=engine)
        logger.info("✅ Database tables created/verified")
    except Exception as e:
        logger.error(f"❌ Failed to create database tables: {str(e)}")
        raise
    
    logger.info("=" * 60)
    logger.info("✅ Application startup complete!")
    logger.info("=" * 60)

# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    """Log shutdown information"""
    logger.info("=" * 60)
    logger.info("🛑 Shutting down Jan Suraksha Backend Server")
    logger.info("=" * 60)

# CORS middleware - Allow all origins in development, specific origins in production
# Note: Cannot use allow_origins=["*"] with allow_credentials=True
# So in development, we explicitly allow localhost origins
if settings.ENVIRONMENT == "development":
    cors_origins_list = ["http://localhost:3000", "http://localhost:3001", "http://127.0.0.1:3000"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    cors_origins = settings.CORS_ORIGINS.split(",") if settings.CORS_ORIGINS else ["http://localhost:3000"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
        allow_headers=["*"],
    )

# Include routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(providers.router)
app.include_router(workers.router)
app.include_router(verification.router)
app.include_router(police.router)
app.include_router(admin.router)


@app.get("/")
async def root():
    """
    Root endpoint
    """
    return {
        "message": "Jan Suraksha API",
        "version": "1.0.0",
        "status": "operational"
    }


@app.get("/health")
async def health_check():
    """
    Health check endpoint
    """
    return {"status": "healthy"}
