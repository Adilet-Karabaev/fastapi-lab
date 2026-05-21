# LeanStock Backend + Frontend Demo

This is my LeanStock project. It is an inventory backend for a company that has tenants, users, warehouses, products, stock balances, suppliers, purchase orders, sales orders, and audit logs.

The main problem I tried to solve is inventory control across several warehouse locations. The backend does not just store products. It checks roles, tenant access, available stock, reservations, transfers, and keeps an immutable transaction history so I can explain what changed in the database after each action.

## What Is Implemented

- Registration, login, refresh, logout, and `/api/auth/me`
- JWT access tokens and refresh token rotation/revocation
- Email verification and password reset endpoints
- RBAC roles: `admin`, `tenant_manager`, `warehouse_operator`, `sales_agent`, `auditor`
- Tenants as company accounts
- Warehouse locations
- Product catalog CRUD
- Inventory adjustment
- Atomic stock transfer between locations with `SELECT FOR UPDATE`
- Sales order creation, Redis-locked reservation with TTL, completion, cancellation, and expired reservation release
- Supplier CRUD
- Purchase order creation
- Dead-stock decay background job and reservation release job
- Reorder forecasting endpoint
- Redis-backed email queue code with completed/failed queue visibility
- Audit logs for important business actions
- Static frontend demo that calls the real backend API
- Postman collection generated from the OpenAPI schema

## Stack

- FastAPI
- SQLModel / SQLAlchemy ORM
- PostgreSQL 15 in Docker
- SQLite for quick local development
- Redis for queue/rate-limit infrastructure
- Docker Compose
- Vanilla HTML/CSS/JS frontend
- Pytest

## Main Files

- `main.py` starts the FastAPI app and connects routers.
- `models.py` contains the database tables.
- `database.py` creates the SQLModel engine and sessions.
- `config.py` loads environment variables.
- `auth_utils.py` handles password hashing, current user lookup, and role checks.
- `jwt_utils.py` creates and verifies JWT tokens.
- `email_service.py` queues and sends email jobs.
- `worker.py` processes queued emails.
- `routers/auth.py` contains auth, email verification, and password reset.
- `routers/inventory.py` contains stock adjustment, transfer, transactions, and forecasting.
- `routers/orders.py` contains sales order workflow.
- `routers/suppliers.py` contains supplier and purchase order workflow.
- `routers/jobs.py` contains demo/admin background job endpoints.
- `frontend/` contains the browser demo.

## Local Run Without Docker

```powershell
cd C:\Users\adile\fastapi-lab
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Open:

```text
http://127.0.0.1:8000/docs
```

## Full Stack With Docker Compose

```powershell
cd C:\Users\adile\fastapi-lab
docker compose up --build
```

Backend:

```text
http://127.0.0.1:8000
```

Frontend:

```text
http://127.0.0.1:8080
```

## Environment

Copy `.env.example` to `.env` and set real values for deployment.

Important variables:

- `DATABASE_URL`
- `REDIS_URL`
- `JWT_SECRET_KEY`
- `JWT_REFRESH_SECRET_KEY`
- `EMAIL_API_KEY`
- `EMAIL_FROM_ADDRESS`
- `EMAIL_VERIFICATION_REQUIRED`
- `FRONTEND_URL`
- `CORS_ORIGINS`
- `ENVIRONMENT`

For production, set `ENVIRONMENT=production` and `EMAIL_VERIFICATION_REQUIRED=true`. The app refuses to boot if critical secrets are missing or email verification is disabled.

## Demo Flow

1. Register a user.
2. Verify email if production verification is enabled.
3. Login and save the access/refresh tokens.
4. Call `/api/auth/me` with `Authorization: Bearer <access_token>`.
5. Create warehouse locations and products.
6. Adjust inventory to add stock.
7. Transfer stock from one location to another.
8. Create a sales order, reserve it, and complete it.
9. Create a supplier and purchase order.
10. Run the dead-stock job, release expired reservations, and check email queue status.

## Tests

```powershell
cd C:\Users\adile\fastapi-lab
.\.venv\Scripts\python.exe -m pytest test_leanstock.py tests -q
```

Current local result:

```text
17 passed
```

If `pytest` is missing locally, install the project dependencies first:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Deployment Notes

The repository includes `docker-compose.yml` for DeployRocks or another Docker Compose compatible host.

For DeployRocks, configure production variables in the platform dashboard. Use service hostnames inside URLs:

```text
DATABASE_URL=postgresql://leanstock:leanstock_password@postgres:5432/leanstock
REDIS_URL=redis://redis:6379/0
EMAIL_VERIFICATION_REQUIRED=true
CORS_ORIGINS=["https://your-frontend-domain.deployrocks.app"]
```

The worker container processes Redis email jobs and starts the scheduled jobs:

- dead-stock decay every 72 hours
- expired reservation release every 5 minutes

After deployment, write the public frontend URL into `DEPLOYED_URL.txt` and the defense video into `VIDEO_LINK.txt`.
