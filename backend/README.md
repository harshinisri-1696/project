# Peramman Parcel Service — Backend (FastAPI + PostgreSQL + JWT)

## Tech Stack
- **API Framework:** Python FastAPI + Pydantic v2
- **Database:** PostgreSQL 16 (SQLAlchemy 2.0 + Alembic migrations)
- **Authentication:** JWT Bearer (`PyJWT`) + `bcrypt` password hashing + Role-Based Access Control (`admin`, `manager`, `collector`)
- **Notifications:** SMS / WhatsApp provider abstraction (`app/services/messaging.py`) with Admin-configurable templates and approval queue (`MESSAGING_REQUIRE_APPROVAL=true`)
- **API Docs:** OpenAPI / Swagger UI at `/docs`, ReDoc at `/redoc`, OpenAPI JSON at `/openapi.json`

## Quick Start (PostgreSQL via Docker Compose)
```bash
docker compose up --build
```
Swagger UI will be available at `http://localhost:8000/docs`.

## Local Python Virtualenv Setup
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Update DATABASE_URL in .env to point to your PostgreSQL instance
uvicorn app.main:app --reload --port 8000
```

## Seeded Demo Credentials
- **Admin:** `admin@peramman.com` / `admin1234`
- **Manager:** `M01_karthik` (or `manager@peramman.com`) / `manager123`
- **Collector:** `aravind_col` (or `aravind@peramman.com`) / `collector123`

## Running Tests
```bash
pytest -v
```
