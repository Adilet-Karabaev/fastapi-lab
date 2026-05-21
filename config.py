from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv 
from datetime import timedelta

load_dotenv() 


class Settings(BaseSettings): 
    # =====================================
    # DATABASE
    # =====================================
    DATABASE_URL: str = "sqlite:///./leanstock.db"
    # For production: postgresql://user:pass@localhost:5432/leanstock
    
    # =====================================
    # APPLICATION
    # =====================================
    APP_NAME: str = "LeanStock Inventory SaaS"
    API_PREFIX: str = "/api"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    VERSION: str = "1.0.0"
    
    # =====================================
    # JWT & SECURITY
    # =====================================
    SECRET_KEY: str = "change-me-in-env-do-not-use-in-production"
    JWT_SECRET_KEY: str = ""
    JWT_REFRESH_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS512"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    EMAIL_VERIFICATION_REQUIRED: bool = False
    
    # =====================================
    # REDIS (for rate limiting, caching, locks)
    # =====================================
    REDIS_URL: str = "redis://localhost:6379"
    REDIS_DB: int = 0
    CACHE_TTL: int = 300  # 5 minutes
    
    # =====================================
    # RATE LIMITING
    # =====================================
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_AUTH: str = "5/minute"
    RATE_LIMIT_WRITE: str = "30/minute"
    RATE_LIMIT_READ: str = "120/minute"
    RATE_LIMIT_ADMIN: str = "10/minute"
    
    # =====================================
    # CORS & SECURITY HEADERS
    # =====================================
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: list[str] = ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
    CORS_ALLOW_HEADERS: list[str] = ["*"]
    
    # =====================================
    # OAUTH2 (Google)
    # =====================================
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/auth/oauth/callback"
    
    # =====================================
    # FRONTEND
    # =====================================
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_PORT: int = 8000
    FRONTEND_PORT: int = 8080

    # =====================================
    # EMAIL
    # =====================================
    EMAIL_PROVIDER: str = "sendgrid"
    EMAIL_API_KEY: str = ""
    EMAIL_FROM_ADDRESS: str = "noreply@example.com"
    
    # =====================================
    # DATABASE POOL (PostgreSQL)
    # =====================================
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_ECHO: bool = False
    
    # =====================================
    # PAGINATION
    # =====================================
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100
    
    # =====================================
    # FILE UPLOADS
    # =====================================
    UPLOAD_DIR: str = "./uploads"
    MAX_FILE_SIZE_MB: int = 10
    
    # =====================================
    # INVENTORY & BUSINESS LOGIC
    # =====================================
    LOW_STOCK_THRESHOLD: int = 10
    DEAD_STOCK_DAYS: int = 30
    DEAD_STOCK_DISCOUNT_PERCENT: float = 10.0

    def model_post_init(self, __context):
        if self.JWT_SECRET_KEY:
            self.SECRET_KEY = self.JWT_SECRET_KEY

        if self.ENVIRONMENT == "production":
            missing = []
            if not self.SECRET_KEY or self.SECRET_KEY == "change-me-in-env-do-not-use-in-production":
                missing.append("JWT_SECRET_KEY")
            if not self.JWT_REFRESH_SECRET_KEY or self.JWT_REFRESH_SECRET_KEY == "change-me-refresh-secret":
                missing.append("JWT_REFRESH_SECRET_KEY")
            if not self.EMAIL_API_KEY:
                missing.append("EMAIL_API_KEY")
            if not self.EMAIL_FROM_ADDRESS or self.EMAIL_FROM_ADDRESS in {"noreply@example.com", "no-reply@example.com"}:
                missing.append("EMAIL_FROM_ADDRESS")
            if not self.EMAIL_VERIFICATION_REQUIRED:
                missing.append("EMAIL_VERIFICATION_REQUIRED=true")
            if "*" in self.CORS_ORIGINS:
                missing.append("CORS_ORIGINS without wildcard")
            if missing:
                raise ValueError(f"Missing required production environment variables: {', '.join(missing)}")
    
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
