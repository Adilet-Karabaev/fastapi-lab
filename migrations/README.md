# Migrations

This directory is reserved for Alembic migration history.

For final submission, generate real migrations with:

```powershell
cd C:\Users\adile\fastapi-lab
.\.venv\Scripts\python.exe -m alembic init migrations
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "initial schema"
.\.venv\Scripts\python.exe -m alembic upgrade head
```

The current local defense database was created from SQLModel metadata for speed. Final grading expects migration files that reproduce the schema from an empty database.
