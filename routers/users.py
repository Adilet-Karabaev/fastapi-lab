"""User management with RBAC"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlmodel import Session, select
from auth_utils import get_current_user, require_role, get_password_hash
from database import get_session
from models import User, UserRole, Tenant, AuditLog
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List

router = APIRouter(prefix="/users", tags=["users"])


class UserCreate(BaseModel):
    tenant_id: int
    email: EmailStr
    full_name: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=8)
    role: UserRole = UserRole.sales_agent


class UserResponse(BaseModel):
    user_id: int
    tenant_id: int
    email: str
    full_name: Optional[str]
    role: str
    is_active: bool
    created_at: str
    last_login: Optional[str]


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.tenant_manager)),
    session: Session = Depends(get_session),
):
    """Create a new user in the system"""
    # Verify tenant access
    if current_user.role == UserRole.tenant_manager and current_user.tenant_id != payload.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    # Check email uniqueness
    existing = session.exec(select(User).where(User.email == payload.email)).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Verify tenant exists
    tenant = session.get(Tenant, payload.tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
    
    # Create user
    user = User(
        tenant_id=payload.tenant_id,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=get_password_hash(payload.password),
        role=payload.role,
        is_active=True
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    
    # Audit log
    audit = AuditLog(
        tenant_id=payload.tenant_id,
        user_id=current_user.user_id,
        action="CREATE",
        entity_type="User",
        entity_id=user.user_id,
        changes={
            "email": payload.email,
            "role": payload.role.value
        }
    )
    session.add(audit)
    session.commit()
    
    return UserResponse(
        user_id=user.user_id,
        tenant_id=user.tenant_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        is_active=user.is_active,
        created_at=user.created_at.isoformat(),
        last_login=user.last_login.isoformat() if user.last_login else None
    )


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Get user details"""
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    # Verify access: admins see all, others only their own tenant
    if current_user.role != UserRole.admin and current_user.tenant_id != user.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    return UserResponse(
        user_id=user.user_id,
        tenant_id=user.tenant_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        is_active=user.is_active,
        created_at=user.created_at.isoformat(),
        last_login=user.last_login.isoformat() if user.last_login else None
    )


@router.get("/tenant/{tenant_id}", response_model=List[UserResponse])
async def list_tenant_users(
    tenant_id: int,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.tenant_manager)),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    session: Session = Depends(get_session),
):
    """List all users in a tenant"""
    # Verify tenant access
    if current_user.role == UserRole.tenant_manager and current_user.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    users = session.exec(
        select(User)
        .where(User.tenant_id == tenant_id)
        .offset(skip)
        .limit(limit)
    ).all()
    
    return [
        UserResponse(
            user_id=u.user_id,
            tenant_id=u.tenant_id,
            email=u.email,
            full_name=u.full_name,
            role=u.role.value,
            is_active=u.is_active,
            created_at=u.created_at.isoformat(),
            last_login=u.last_login.isoformat() if u.last_login else None
        )
        for u in users
    ]


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    payload: UserUpdate,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.tenant_manager)),
    session: Session = Depends(get_session),
):
    """Update user details"""
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    # Verify access
    if current_user.role == UserRole.tenant_manager and current_user.tenant_id != user.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    old_data = {
        "full_name": user.full_name,
        "role": user.role.value,
        "is_active": user.is_active
    }
    changes = {}
    
    if payload.full_name:
        user.full_name = payload.full_name
        changes["full_name"] = (old_data["full_name"], payload.full_name)
    
    if payload.role:
        user.role = payload.role
        changes["role"] = (old_data["role"], payload.role.value)
    
    if payload.is_active is not None:
        user.is_active = payload.is_active
        changes["is_active"] = (old_data["is_active"], payload.is_active)
    
    session.add(user)
    session.commit()
    session.refresh(user)
    
    # Audit log
    if changes:
        audit = AuditLog(
            tenant_id=user.tenant_id,
            user_id=current_user.user_id,
            action="UPDATE",
            entity_type="User",
            entity_id=user.user_id,
            changes=changes
        )
        session.add(audit)
        session.commit()
    
    return UserResponse(
        user_id=user.user_id,
        tenant_id=user.tenant_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        is_active=user.is_active,
        created_at=user.created_at.isoformat(),
        last_login=user.last_login.isoformat() if user.last_login else None
    )


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    current_user: User = Depends(require_role(UserRole.admin)),
    session: Session = Depends(get_session),
):
    """Soft-delete a user (deactivate)"""
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    user.is_active = False
    session.add(user)
    
    # Audit log
    audit = AuditLog(
        tenant_id=user.tenant_id,
        user_id=current_user.user_id,
        action="DELETE",
        entity_type="User",
        entity_id=user.user_id,
        changes={"is_active": (True, False)}
    )
    session.add(audit)
    session.commit()
    
    return None
