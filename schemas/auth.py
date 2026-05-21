"""Authentication request/response schemas"""
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional


class RegisterRequest(BaseModel):
    """User registration request"""
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=8, description="Password (min 8 chars, uppercase, lowercase, digit)")
    full_name: str = Field(..., min_length=1, max_length=255, description="User's full name")
    company_name: Optional[str] = Field(None, max_length=255, description="Company/organization name")


class LoginRequest(BaseModel):
    """User login request"""
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=6, description="User password")


class RefreshTokenRequest(BaseModel):
    """Token refresh request"""
    refresh_token: str = Field(..., description="Valid refresh token")


class VerifyEmailRequest(BaseModel):
    """Email verification request."""
    token: str = Field(..., min_length=16, description="Verification token from email")


class PasswordResetRequest(BaseModel):
    """Request password reset email."""
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Set a new password using reset token."""
    token: str = Field(..., min_length=16)
    new_password: str = Field(..., min_length=8)


class TokenResponse(BaseModel):
    """Token response with access and refresh tokens"""
    access_token: str = Field(..., description="JWT access token (30 min expiry)")
    refresh_token: Optional[str] = Field(None, description="Refresh token (7 day expiry)")
    token_type: str = Field(default="bearer", description="Token type (always 'bearer')")
    expires_in: int = Field(..., description="Access token expiry in seconds")

    class Config:
        json_schema_extra = {
            "example": {
                "access_token": "eyJhbGc...",
                "refresh_token": "eyJhbGc...",
                "token_type": "bearer",
                "expires_in": 1800
            }
        }


class UserResponse(BaseModel):
    """User information response"""
    user_id: int
    email: str
    full_name: Optional[str]
    role: str
    tenant_id: int
    is_active: bool
    created_at: str
    last_login: Optional[str]
