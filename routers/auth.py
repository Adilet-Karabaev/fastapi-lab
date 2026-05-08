"""Authentication endpoints with JWT, refresh tokens, and RBAC."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlmodel import Session, select

from auth_utils import (
    check_password_strength,
    get_current_user,
    get_password_hash,
    hash_token,
    verify_password,
)
from database import get_session
from jwt_utils import create_access_token, create_refresh_token, decode_token
from lib.rate_limit import limiter
from models import RefreshToken, Tenant, User, UserRole
from schemas.auth import LoginRequest, RefreshTokenRequest, RegisterRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def register(
    request: Request,  # required by SlowAPI decorator
    payload: RegisterRequest,
    session: Session = Depends(get_session),
):
    existing = session.exec(select(User).where(User.email == payload.email)).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    is_valid, strength_info = check_password_strength(payload.password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "Password does not meet strength requirements",
                "requirements": strength_info,
            },
        )

    tenant = Tenant(name=payload.company_name or payload.full_name)
    session.add(tenant)
    session.flush()

    user = User(
        tenant_id=tenant.tenant_id,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=get_password_hash(payload.password),
        role=UserRole.admin,
        is_active=True,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    access_token = create_access_token(
        {
            "sub": str(user.user_id),
            "email": user.email,
            "role": user.role.value,
            "tenant_id": str(user.tenant_id),
        }
    )
    refresh_token = create_refresh_token(
        {
            "sub": str(user.user_id),
            "email": user.email,
            "role": user.role.value,
            "tenant_id": str(user.tenant_id),
        }
    )

    session.add(
        RefreshToken(
            user_id=user.user_id,
            token_hash=hash_token(refresh_token),
            expires_at=datetime.utcnow() + timedelta(days=7),
            revoked=False,
        )
    )
    session.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=30 * 60,
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("5/minute")
async def login(
    request: Request,  # required by SlowAPI decorator
    credentials: LoginRequest,
    session: Session = Depends(get_session),
):
    user = session.exec(select(User).where(User.email == credentials.email)).first()
    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is deactivated")

    user.last_login = datetime.utcnow()
    session.add(user)
    session.commit()

    access_token = create_access_token(
        {
            "sub": str(user.user_id),
            "email": user.email,
            "role": user.role.value,
            "tenant_id": str(user.tenant_id),
        }
    )
    refresh_token = create_refresh_token(
        {
            "sub": str(user.user_id),
            "email": user.email,
            "role": user.role.value,
            "tenant_id": str(user.tenant_id),
        }
    )

    session.add(
        RefreshToken(
            user_id=user.user_id,
            token_hash=hash_token(refresh_token),
            expires_at=datetime.utcnow() + timedelta(days=7),
            revoked=False,
        )
    )
    session.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=30 * 60,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    payload: RefreshTokenRequest,
    session: Session = Depends(get_session),
):
    try:
        token_payload = decode_token(payload.refresh_token, token_type="refresh")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = int(token_payload.get("sub"))
    user = session.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")

    token_hash = hash_token(payload.refresh_token)
    db_token = session.exec(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.token_hash == token_hash,
            RefreshToken.revoked == False,
        )
    ).first()

    if not db_token or db_token.expires_at < datetime.utcnow():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired or revoked")

    new_access_token = create_access_token(
        {
            "sub": str(user.user_id),
            "email": user.email,
            "role": user.role.value,
            "tenant_id": str(user.tenant_id),
        }
    )

    return TokenResponse(
        access_token=new_access_token,
        refresh_token=payload.refresh_token,
        token_type="bearer",
        expires_in=30 * 60,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: RefreshTokenRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    token_hash = hash_token(payload.refresh_token)
    db_token = session.exec(
        select(RefreshToken).where(
            RefreshToken.user_id == current_user.user_id,
            RefreshToken.token_hash == token_hash,
        )
    ).first()
    if db_token:
        db_token.revoked = True
        session.add(db_token)
        session.commit()
    return None


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    tokens = session.exec(select(RefreshToken).where(RefreshToken.user_id == current_user.user_id)).all()
    for token in tokens:
        token.revoked = True
        session.add(token)
    session.commit()
    return None


@router.get("/me", response_model=dict)
async def get_user_info(current_user: User = Depends(get_current_user)):
    return {
        "user_id": current_user.user_id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role.value,
        "tenant_id": current_user.tenant_id,
        "is_active": current_user.is_active,
        "created_at": current_user.created_at.isoformat(),
        "last_login": current_user.last_login.isoformat() if current_user.last_login else None,
    }
