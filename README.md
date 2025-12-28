# Jan Suraksha Backend

National Last-Mile Trust & Verification Platform - Backend API

## Tech Stack

- FastAPI (Python)
- SQLAlchemy (SQL Database)
- JWT Authentication
- Redis (for OTP and sessions)
- MySQL/PostgreSQL compatible

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Create `.env` file from `.env.example`:
```bash
cp .env.example .env
```

3. Configure database and Redis in `.env`:
```
DATABASE_URL=mysql+pymysql://user:password@localhost:3306/jansuraksha_db
REDIS_HOST=localhost
REDIS_PORT=6379
SECRET_KEY=your-secret-key-here
```

4. Create database:
```sql
CREATE DATABASE jansuraksha_db;
```

5. Run migrations (tables are auto-created on first run):
```bash
uvicorn app.main:app --reload
```

6. API will be available at `http://localhost:8000`
7. API documentation at `http://localhost:8000/docs`

## API Endpoints

### Authentication
- `POST /auth/request-otp` - Request OTP
- `POST /auth/verify-otp` - Verify OTP
- `POST /auth/signup` - User signup
- `POST /auth/login` - User login
- `POST /auth/refresh` - Refresh token

### Users
- `GET /users/me` - Get current user
- `PUT /users/me` - Update current user

### Providers
- `POST /providers/register` - Register provider
- `GET /providers/me` - Get provider profile
- `PUT /providers/me` - Update provider profile
- `GET /providers/workers` - Get provider's workers
- `POST /providers/workers/{id}/suspend` - Suspend worker

### Workers
- `POST /workers/onboard` - Onboard worker
- `GET /workers/me` - Get worker profile
- `PUT /workers/me` - Update worker profile

### Verification
- `POST /verify/agent` - Verify agent (citizen endpoint)
- `POST /verify/aeps/intent` - AePS transaction intent
- `POST /verify/aeps/confirm` - Confirm AePS transaction

### Police
- `GET /police/search` - Search agent
- `GET /police/agent/{id}` - Get agent details
- `POST /police/verify` - Create police verification
- `POST /police/suspend` - Suspend agent
- `POST /police/incident` - Log incident

### Admin
- `GET /admin/dashboard` - Admin dashboard stats
- `GET /admin/users` - List users
- `POST /admin/users/{id}/suspend` - Suspend user
- `POST /admin/users/{id}/activate` - Activate user
- `GET /admin/audit-logs` - Get audit logs

## Database Models

- **User** - Authentication and user profiles
- **Provider** - Service providers (Zomato, Amazon, etc.)
- **Worker** - Delivery workers and AePS agents
- **WorkerProvider** - Many-to-many relationship
- **VerificationLog** - Verification request logs
- **PoliceVerification** - Police verification records
- **RiskScore** - AI risk score history
- **Incident** - Fraud attempts and incidents

## Security Features

- JWT-based authentication
- Password hashing with bcrypt
- OTP verification via Redis
- Role-based access control
- No raw Aadhaar storage (tokenized references only)
- DPDP compliant design

