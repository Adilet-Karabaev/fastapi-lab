import hashlib
from typing import Tuple
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlmodel import Session, select
from passlib.context import CryptContext
from jwt_utils import decode_token
from database import get_session
from models import User, UserRole

# Password hashing context.
# Prefer pbkdf2_sha256 for broad compatibility (e.g., newer Python builds),
# while still allowing bcrypt verification for previously issued hashes.
pwd_context = CryptContext(
    schemes=["pbkdf2_sha256", "bcrypt"],
    deprecated="auto",
)

security = HTTPBearer()

def get_password_hash(password: str) -> str:
    """Hash password using bcrypt with salt."""
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify plain password against bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)

def check_password_strength(password: str) -> Tuple[bool, dict]:
    """Check password strength according to rules."""
    strength_info = {
        "length_ok": len(password) >= 8,
        "has_upper": any(c.isupper() for c in password),
        "has_lower": any(c.islower() for c in password),
        "has_digit": any(c.isdigit() for c in password),
        "has_special": any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in password),
    }
    
    is_valid = (
        strength_info["length_ok"] and 
        strength_info["has_upper"] and 
        strength_info["has_lower"] and 
        strength_info["has_digit"]
    )
    
    return is_valid, strength_info

def hash_token(token: str) -> str:
    """Hash token using SHA256 for secure storage."""
    return hashlib.sha256(token.encode()).hexdigest()

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: Session = Depends(get_session)
) -> User:
    """Extract and validate JWT token, return current user."""
    token = credentials.credentials
    try:
        payload = decode_token(token, token_type="access")
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, 
                detail="Invalid token"
            )
        
        user = session.get(User, int(user_id))
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, 
                detail="User not found or inactive"
            )
        
        return user
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="Invalid token"
        )

def require_role(*roles: UserRole):
    """Create RBAC dependency for required roles."""
    def role_checker(current_user: User = Depends(get_current_user)):
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role {current_user.role} is not authorized for this action"
            )
        return current_user
    return role_checker
