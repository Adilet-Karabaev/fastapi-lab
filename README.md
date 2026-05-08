# FastAPI Lab - Inventory Backend

This is my backend project for an inventory management system. I built it with FastAPI and SQLModel. The main idea is simple: a company can have users, warehouses, products, stock records, orders, and audit logs.

The most important part of the project is the inventory logic. For example, stock can be transferred from one warehouse location to another, and the backend checks that the user has access, the product matches, and there is enough available stock.

## What I Implemented

- User registration and login
- JWT access tokens
- Refresh tokens
- Logout with refresh token revocation
- Protected endpoint for current user: `/api/auth/me`
- Role-based access control
- Tenants, which represent companies
- Warehouse locations
- Products
- Inventory items
- Stock adjustment
- Stock transfer between warehouses
- Orders with reservation and completion flow
- Audit logs for important actions
- Swagger documentation
- Basic tests for auth, inventory, orders, RBAC, and business rules

## Tech Stack

- FastAPI
- SQLModel
- SQLite for local development
- JWT for authentication
- SlowAPI for rate limiting
- Pytest for tests

## Project Structure

The main files I work with are:

- `main.py` - starts the FastAPI app and connects all routers
- `config.py` - stores settings from environment variables
- `database.py` - creates the database engine and sessions
- `models.py` - contains SQLModel database models
- `auth_utils.py` - password hashing, current user check, and role checks
- `jwt_utils.py` - creates and verifies JWT tokens
- `routers/auth.py` - register, login, refresh, logout, me
- `routers/inventory.py` - stock adjustment, transfer, inventory history
- `routers/orders.py` - order creation, reservation, completion, cancellation
- `routers/products.py` - product endpoints
- `routers/locations.py` - warehouse location endpoints
- `routers/users.py` - user management
- `routers/audit.py` - audit log endpoints

## How To Run

From the project folder:

```powershell
cd C:\Users\adile\fastapi-lab
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Then open:

```text
http://127.0.0.1:8000/docs
```

## Environment

The real `.env` file is not committed to GitHub. I included `.env.example` to show what variables are needed.

For local testing I use:

```text
DATABASE_URL=sqlite:///./fastapi_lab.db
SECRET_KEY=change-me
FRONTEND_URL=http://127.0.0.1:5173
```

## Main Demo Flow

For Postman defense I show this order:

1. `POST /api/auth/register`
2. `POST /api/auth/login`
3. `GET /api/auth/me`
4. `POST /api/auth/refresh`
5. `POST /api/auth/logout`
6. `POST /api/inventory/transfer`

The login response gives two tokens:

- `access_token` - used in `Authorization: Bearer <token>`
- `refresh_token` - used to get a new access token or to logout

## Example Transfer Request

Endpoint:

```text
POST /api/inventory/transfer
```

Body:

```json
{
  "source_inventory_id": 1,
  "destination_location_id": 2,
  "product_id": 1,
  "quantity": 1,
  "reason": "Defense demo transfer"
}
```

This endpoint checks:

- source inventory exists
- destination warehouse exists
- user belongs to the correct tenant
- product id matches the source inventory
- available stock is enough

If everything is valid, it subtracts quantity from the source inventory and adds it to the destination inventory.

## Tests

Run tests with:

```powershell
cd C:\Users\adile\fastapi-lab
.\.venv\Scripts\python.exe -m pytest test_leanstock.py tests -q
```

Current result:

```text
17 passed
```

## API Documentation

FastAPI automatically generates Swagger docs:

```text
http://127.0.0.1:8000/docs
```

I also included:

```text
openapi.yaml
```

## Notes

This version is ready for local demonstration with Postman. Some production features, like real email verification, full Redis worker queue, and complete Alembic migration history, are planned for the next stage.
