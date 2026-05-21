"""Tenant management endpoints - multi-tenancy support"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from auth_utils import get_current_user, require_role
from database import get_session
from models import Tenant, User, UserRole, AuditLog
from datetime import datetime
from pydantic import BaseModel, Field
from typing import Optional, List

router = APIRouter(prefix="/tenants", tags=["tenants"])


class TenantCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)


class TenantResponse(BaseModel):
    tenant_id: int
    name: str
    active: bool
    created_at: str


class TenantUpdate(BaseModel):
    name: Optional[str] = None
    active: Optional[bool] = None


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    payload: TenantCreate,
    current_user: User = Depends(require_role(UserRole.admin)),
    session: Session = Depends(get_session),
):
    """Create a new tenant (admin only)"""
    tenant = Tenant(name=payload.name, active=True)
    session.add(tenant)
    session.commit()
    session.refresh(tenant)
    
    # Audit log
    audit = AuditLog(
        tenant_id=tenant.tenant_id,
        user_id=current_user.user_id,
        action="CREATE",
        entity_type="Tenant",
        entity_id=tenant.tenant_id,
        changes={"name": payload.name}
    )
    session.add(audit)
    session.commit()
    
    return TenantResponse(
        tenant_id=tenant.tenant_id,
        name=tenant.name,
        active=tenant.active,
        created_at=tenant.created_at.isoformat()
    )


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Get tenant details (users can only access their own tenant)"""
    if current_user.tenant_id != tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    tenant = session.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    return TenantResponse(
        tenant_id=tenant.tenant_id,
        name=tenant.name,
        active=tenant.active,
        created_at=tenant.created_at.isoformat()
    )


@router.get("", response_model=List[TenantResponse])
async def list_tenants(
    current_user: User = Depends(require_role(UserRole.admin)),
    session: Session = Depends(get_session),
):
    """List all tenants (admin only)"""
    tenants = session.exec(select(Tenant)).all()
    return [
        TenantResponse(
            tenant_id=t.tenant_id,
            name=t.name,
            active=t.active,
            created_at=t.created_at.isoformat()
        )
        for t in tenants
    ]


@router.patch("/{tenant_id}", response_model=TenantResponse)
async def update_tenant(
    tenant_id: int,
    payload: TenantUpdate,
    current_user: User = Depends(require_role(UserRole.admin)),
    session: Session = Depends(get_session),
):
    """Update tenant (admin only)"""
    tenant = session.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    old_data = {"name": tenant.name, "active": tenant.active}
    
    if payload.name:
        tenant.name = payload.name
    if payload.active is not None:
        tenant.active = payload.active
    
    session.add(tenant)
    session.commit()
    session.refresh(tenant)
    
    # Audit log
    changes = {}
    if payload.name:
        changes["name"] = (old_data["name"], payload.name)
    if payload.active is not None:
        changes["active"] = (old_data["active"], payload.active)
    
    audit = AuditLog(
        tenant_id=tenant.tenant_id,
        user_id=current_user.user_id,
        action="UPDATE",
        entity_type="Tenant",
        entity_id=tenant.tenant_id,
        changes=changes
    )
    session.add(audit)
    session.commit()
    
    return TenantResponse(
        tenant_id=tenant.tenant_id,
        name=tenant.name,
        active=tenant.active,
        created_at=tenant.created_at.isoformat()
    )
    
    db_tenant = Tenant(name=tenant.name)
    session.add(db_tenant)
    session.commit()
    session.refresh(db_tenant)
    return db_tenant


@router.get('/', response_model=List[TenantResponse])
def get_tenants(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail='Only admins can view all tenants')
    
    tenants = session.exec(select(Tenant)).all()
    return [
        TenantResponse(
            tenant_id=tenant.tenant_id,
            name=tenant.name,
            active=tenant.active,
            created_at=tenant.created_at.isoformat()
        )
        for tenant in tenants
    ]


@router.put('/{tenant_id}', response_model=TenantResponse)
def update_tenant(
    tenant_id: int,
    tenant_update: TenantCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail='Only admins can update tenants')
    
    tenant = session.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail='Tenant not found')

    old_name = tenant.name
    tenant.name = tenant_update.name
    session.add(tenant)
    session.commit()
    session.refresh(tenant)

    audit = AuditLog(
        tenant_id=tenant.tenant_id,
        user_id=current_user.user_id,
        action="UPDATE",
        entity_type="Tenant",
        entity_id=tenant.tenant_id,
        changes={"name": (old_name, tenant_update.name)}
    )
    session.add(audit)
    session.commit()

    return TenantResponse(
        tenant_id=tenant.tenant_id,
        name=tenant.name,
        active=tenant.active,
        created_at=tenant.created_at.isoformat()
    )


@router.delete('/{tenant_id}')
def delete_tenant(
    tenant_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail='Only admins can delete tenants')
    
    tenant = session.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail='Tenant not found')

    tenant.active = False
    session.add(tenant)

    audit = AuditLog(
        tenant_id=tenant.tenant_id,
        user_id=current_user.user_id,
        action="DELETE",
        entity_type="Tenant",
        entity_id=tenant.tenant_id,
        changes={"active": (True, False)}
    )
    session.add(audit)
    session.commit()
    return {'message': 'Tenant deactivated'}
