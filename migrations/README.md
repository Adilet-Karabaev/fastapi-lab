# Migrations

This directory contains the Alembic migration history for the final schema.

Run migrations locally or in production with:

```powershell
cd C:\Users\adile\fastapi-lab
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Create future schema changes with:

```powershell
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe change"
```
