from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from datetime import datetime
from contextlib import asynccontextmanager
from database import create_db_and_tables
from routers import users, auth, tenants, locations, products, inventory, orders, audit, jobs, suppliers
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from lib.rate_limit import limiter
from middleware.security import SecurityHeadersMiddleware
from config import settings
from sqlalchemy.exc import SQLAlchemyError

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting up... Creating database tables")
    try:
        create_db_and_tables()
        print("✅ Database tables ready")
    except Exception as e:
        print(f"⚠️ Database warning: {e}")
    yield
    print("Shutting down...")

app = FastAPI(
    title="LeanStock Inventory Management API",
    description="Multi-tenant inventory management system with real-time stock tracking",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-CSRF-Token"],
    max_age=86400
)

# Security headers middleware
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(SlowAPIMiddleware)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Global exception handler for database errors
@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    """Hide database details in production"""
    print(f"Database error: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "Internal Server Error"} if not settings.DEBUG else {"error": str(exc)}
    )

# Request logging middleware
@app.middleware("http")
async def log_requests(request, call_next):
    ts = datetime.now().isoformat()
    print(f"[{ts}] {request.method} {request.url.path}")
    response = await call_next(request)
    return response

# Include API routers
app.include_router(auth.router, prefix='/api')
app.include_router(tenants.router, prefix='/api')
app.include_router(locations.router, prefix='/api')
app.include_router(products.router, prefix='/api')
app.include_router(inventory.router, prefix='/api')
app.include_router(orders.router, prefix='/api')
app.include_router(suppliers.router, prefix='/api')
app.include_router(audit.router, prefix='/api')
app.include_router(users.router, prefix='/api')
app.include_router(jobs.router, prefix='/api')

@app.get("/")
def root():
    return {
        "service": "LeanStock Inventory Management API",
        "version": "1.0.0",
        "docs": "/docs",
        "description": "Multi-tenant inventory management with RBAC, audit logging, and real-time stock tracking"
    }

@app.get("/api/status")
def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "framework": "FastAPI",
        "database": "PostgreSQL with SQLModel",
        "version": "1.0.0"
    }
