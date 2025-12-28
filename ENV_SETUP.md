# Environment Setup Guide

## Backend Environment Variables

### Required Variables

1. **DATABASE_URL** - Database connection string
   - MySQL: `mysql+pymysql://user:password@localhost:3306/jansuraksha_db`
   - PostgreSQL: `postgresql://user:password@localhost:5432/jansuraksha_db`

2. **SECRET_KEY** - JWT secret key (generate a strong one!)
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

3. **REDIS_HOST** - Redis server host (default: localhost)
4. **REDIS_PORT** - Redis server port (default: 6379)

### Optional Variables

- **SMTP_*** - Email configuration for OTP and notifications
- **CORS_ORIGINS** - Comma-separated list of allowed origins
- **LOG_LEVEL** - Logging level (DEBUG, INFO, WARNING, ERROR)

## Frontend Environment Variables

### Required Variables

1. **NEXT_PUBLIC_API_URL** - Backend API URL
   - Development: `http://localhost:8000`
   - Production: Your production API URL

### Optional Variables

- **NEXT_PUBLIC_APP_NAME** - Application name
- **NEXT_PUBLIC_ENVIRONMENT** - Environment (development/staging/production)

## Setup Instructions

### Backend

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` with your configuration:
   ```bash
   # Update database credentials
   DATABASE_URL=mysql+pymysql://your_user:your_password@localhost:3306/jansuraksha_db
   
   # Generate and set secret key
   SECRET_KEY=your-generated-secret-key-here
   
   # Update Redis if needed
   REDIS_HOST=localhost
   REDIS_PORT=6379
   ```

3. Make sure `.env` is in `.gitignore` (already included)

### Frontend

1. Copy `.env.local.example` to `.env.local`:
   ```bash
   cp .env.local.example .env.local
   ```

2. Edit `.env.local` with your configuration:
   ```bash
   NEXT_PUBLIC_API_URL=http://localhost:8000
   ```

3. Make sure `.env.local` is in `.gitignore` (already included)

## Security Notes

⚠️ **Never commit `.env` or `.env.local` files to version control!**

- Both `.gitignore` files already exclude these files
- Use `.env.example` and `.env.local.example` as templates
- Generate strong secret keys for production
- Use different credentials for development and production

## Production Checklist

- [ ] Generate strong SECRET_KEY
- [ ] Use production database credentials
- [ ] Configure production Redis
- [ ] Set up SMTP for email notifications
- [ ] Update CORS_ORIGINS for production domain
- [ ] Set ENVIRONMENT=production
- [ ] Update NEXT_PUBLIC_API_URL to production API
- [ ] Enable rate limiting if needed
- [ ] Configure proper logging

