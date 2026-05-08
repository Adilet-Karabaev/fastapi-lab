# LeanStock Inventory Management API

LeanStock is a FastAPI backend for multi-tenant inventory management. It supports JWT authentication, refresh-token revocation, role-based access control, warehouse locations, product catalog management, stock transfer, order reservation/fulfillment, audit logs, rate limiting, and a scheduled dead-stock decay job.

## Business Problem

Small warehouse operators often track stock manually across multiple locations. That creates overselling, missing audit trails, weak access control, and slow reconciliation. LeanStock centralizes warehouse stock, enforces tenant isolation, records inventory transactions, and exposes the system through documented API endpoints that can be demonstrated in Postman.

## Architecture

- **Framework:** FastAPI
- **ORM:** SQLModel / SQLAlchemy only
- **Database:** SQLite for local demo, PostgreSQL-compatible configuration for production
- **Auth:** JWT access tokens plus persisted refresh-token hashes
- **Authorization:** role-based dependencies per endpoint
- **Rate limiting:** SlowAPI
- **Background processing:** APScheduler dead-stock decay job; Redis URL is configured for production queue integration
- **Docs:** Swagger UI at `/docs`, OpenAPI JSON at `/openapi.json`

## Core Workflows

1. **Auth lifecycle:** register, login, access protected route, refresh access token, logout.
2. **Warehouse setup:** create tenant, location, product, and inventory item.
3. **Inventory transfer:** move stock between warehouse locations with tenant checks, product validation, available-stock checks, and immutable inventory transactions.
4. **Order flow:** create sales/purchase order, reserve stock, complete order, cancel order.
5. **Audit flow:** inspect audit logs by entity, user, order, and summary.
6. **Background job:** run dead-stock decay to update aged inventory discounts.

## Local Setup

```powershell
cd C:\Users\adile\fastapi-lab
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Open:

```text
http://127.0.0.1:8000/docs
```

## Tests

```powershell
cd C:\Users\adile\fastapi-lab
.\.venv\Scripts\python.exe -m pytest -q
```

## Postman Defense Flow

Import the prepared files from the Codex workspace:

- `FastAPI_Lab_Oral_Defense.postman_collection.json`
- `FastAPI_Lab_Local.postman_environment.json`

Then show these tabs:

1. `POST /api/auth/register`
2. `POST /api/auth/login`
3. `GET /api/auth/me`
4. `POST /api/auth/refresh`
5. `POST /api/auth/logout`
6. `POST /api/inventory/transfer`
7. `POST /api/jobs/dead-stock-decay`

Use `user@example.com` / `StrongPassword123` for the seeded local demo account.

## Production Readiness Notes

The current local demo is suitable for pre-defense of auth, RBAC, inventory transfer, audit logging, and Swagger/Postman workflows. Before a real production deployment, fill real email provider credentials, run a PostgreSQL database, add a Redis-backed worker process, and apply Alembic migrations instead of relying on `SQLModel.metadata.create_all`.

## Known Gaps To Close Before Final Grading

- Real email verification and password reset require SMTP/SendGrid credentials.
- Redis-backed queue visibility is documented but not fully wired into a separate worker process.
- Alembic migration scaffolding exists; generate real revision history before final submission.
- Git must be installed locally and the repository pushed to GitHub.
