"""Warehouse location management endpoints"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from auth_utils import get_current_user, require_role
from database import get_session
from models import WarehouseLocation, User, UserRole, Tenant, AuditLog
from pydantic import BaseModel, Field
from typing import Optional, List

router = APIRouter(prefix="/locations", tags=["warehouse-locations"])


class LocationCreate(BaseModel):
    tenant_id: int = Field(..., description="Tenant ID")
    name: str = Field(..., min_length=1, max_length=100)
    address: str = Field(..., min_length=1, max_length=255)


class LocationResponse(BaseModel):
    location_id: int
    tenant_id: int
    name: str
    address: str
    active: bool
    created_at: str


class LocationUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    active: Optional[bool] = None


@router.post("", response_model=LocationResponse, status_code=status.HTTP_201_CREATED)
async def create_location(
    payload: LocationCreate,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.tenant_manager)),
    session: Session = Depends(get_session),
):
    """Create a warehouse location"""
    # Verify tenant access
    if current_user.role == UserRole.tenant_manager and current_user.tenant_id != payload.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    # Verify tenant exists
    tenant = session.get(Tenant, payload.tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
    
    location = WarehouseLocation(
        tenant_id=payload.tenant_id,
        name=payload.name,
        address=payload.address,
        active=True
    )
    session.add(location)
    session.commit()
    session.refresh(location)
    
    # Audit log
    audit = AuditLog(
        tenant_id=payload.tenant_id,
        user_id=current_user.user_id,
        action="CREATE",
        entity_type="WarehouseLocation",
        entity_id=location.location_id,
        changes={"name": payload.name, "address": payload.address}
    )
    session.add(audit)
    session.commit()
    
    return LocationResponse(
        location_id=location.location_id,
        tenant_id=location.tenant_id,
        name=location.name,
        address=location.address,
        active=location.active,
        created_at=location.created_at.isoformat()
    )


@router.get("/{location_id}", response_model=LocationResponse)
async def get_location(
    location_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Get location details"""
    location = session.get(WarehouseLocation, location_id)
    if not location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    # Verify tenant access
    if current_user.tenant_id != location.tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    return LocationResponse(
        location_id=location.location_id,
        tenant_id=location.tenant_id,
        name=location.name,
        address=location.address,
        active=location.active,
        created_at=location.created_at.isoformat()
    )


@router.get("/tenant/{tenant_id}", response_model=List[LocationResponse])
async def list_tenant_locations(
    tenant_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """List all warehouse locations for a tenant"""
    # Verify tenant access
    if current_user.tenant_id != tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    locations = session.exec(
        select(WarehouseLocation).where(WarehouseLocation.tenant_id == tenant_id)
    ).all()
    
    return [
        LocationResponse(
            location_id=loc.location_id,
            tenant_id=loc.tenant_id,
            name=loc.name,
            address=loc.address,
            active=loc.active,
            created_at=loc.created_at.isoformat()
        )
        for loc in locations
    ]


@router.patch("/{location_id}", response_model=LocationResponse)
async def update_location(
    location_id: int,
    payload: LocationUpdate,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.tenant_manager)),
    session: Session = Depends(get_session),
):
    """Update warehouse location"""
    location = session.get(WarehouseLocation, location_id)
    if not location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    # Verify tenant access
    if current_user.role == UserRole.tenant_manager and current_user.tenant_id != location.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    old_data = {"name": location.name, "address": location.address, "active": location.active}
    changes = {}
    
    if payload.name:
        location.name = payload.name
        changes["name"] = (old_data["name"], payload.name)
    if payload.address:
        location.address = payload.address
        changes["address"] = (old_data["address"], payload.address)
    if payload.active is not None:
        location.active = payload.active
        changes["active"] = (old_data["active"], payload.active)
    
    session.add(location)
    session.commit()
    session.refresh(location)
    
    # Audit log
    if changes:
        audit = AuditLog(
            tenant_id=location.tenant_id,
            user_id=current_user.user_id,
            action="UPDATE",
            entity_type="WarehouseLocation",
            entity_id=location.location_id,
            changes=changes
        )
        session.add(audit)
        session.commit()
    
    return LocationResponse(
        location_id=location.location_id,
        tenant_id=location.tenant_id,
        name=location.name,
        address=location.address,
        active=location.active,
        created_at=location.created_at.isoformat()
    )


