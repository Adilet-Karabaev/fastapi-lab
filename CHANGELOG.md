# Changelog

## 2026-05-08

- Added pre-defense documentation and environment template.
- Added Postman-ready defense flow for auth and inventory transfer.
- Added background job trigger endpoint for the dead-stock decay workflow.
- Added migration scaffolding and tests package structure.

## Architectural Notes

- API behavior is documented through FastAPI `/docs` and `openapi.yaml`.
- All database access in application code goes through SQLModel/SQLAlchemy ORM.
- SQLite is used for local defense, while `DATABASE_URL` supports PostgreSQL for production.
