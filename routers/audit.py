"""Audit logging endpoints - compliance and audit trail"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlmodel import Session, select
from auth_utils import get_current_user, require_role
from database import get_session
from models import AuditLog, User, UserRole
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditLogResponse(BaseModel):
    audit_id: int
    tenant_id: int
    user_id: Optional[int]
    order_id: Optional[int]
    action: str
    entity_type: str
    entity_id: int
    changes: Optional[dict]
    ip_address: Optional[str]
    timestamp: str


@router.get("/logs", response_model=List[AuditLogResponse])
async def list_audit_logs(
    current_user: User = Depends(require_role(UserRole.admin, UserRole.auditor)),
    entity_type: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    session: Session = Depends(get_session),
):
    """List audit logs with filtering (admin/auditor only)"""
    query = select(AuditLog)
    
    # Filter by tenant if auditor
    if current_user.role == UserRole.auditor:
        query = query.where(AuditLog.tenant_id == current_user.tenant_id)
    
    # Filter by entity type if provided
    if entity_type:
        query = query.where(AuditLog.entity_type == entity_type)
    
    # Filter by action if provided
    if action:
        query = query.where(AuditLog.action == action)
    
    logs = session.exec(
        query.order_by(AuditLog.timestamp.desc()).offset(skip).limit(limit)
    ).all()
    
    return [
        AuditLogResponse(
            audit_id=log.audit_id,
            tenant_id=log.tenant_id,
            user_id=log.user_id,
            order_id=log.order_id,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            changes=log.changes,
            ip_address=log.ip_address,
            timestamp=log.timestamp.isoformat()
        )
        for log in logs
    ]


@router.get("/logs/entity/{entity_type}/{entity_id}", response_model=List[AuditLogResponse])
async def get_entity_audit_trail(
    entity_type: str,
    entity_id: int,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.auditor)),
    session: Session = Depends(get_session),
):
    """Get complete audit trail for a specific entity"""
    logs = session.exec(
        select(AuditLog)
        .where(
            AuditLog.entity_type == entity_type,
            AuditLog.entity_id == entity_id
        )
        .order_by(AuditLog.timestamp.desc())
    ).all()
    
    # Filter by tenant for auditor role
    if current_user.role == UserRole.auditor:
        logs = [log for log in logs if log.tenant_id == current_user.tenant_id]
    
    if not logs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    return [
        AuditLogResponse(
            audit_id=log.audit_id,
            tenant_id=log.tenant_id,
            user_id=log.user_id,
            order_id=log.order_id,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            changes=log.changes,
            ip_address=log.ip_address,
            timestamp=log.timestamp.isoformat()
        )
        for log in logs
    ]


@router.get("/user/{user_id}/activity", response_model=List[AuditLogResponse])
async def get_user_activity(
    user_id: int,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.auditor)),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    session: Session = Depends(get_session),
):
    """Get all actions performed by a specific user"""
    logs = session.exec(
        select(AuditLog)
        .where(AuditLog.user_id == user_id)
        .order_by(AuditLog.timestamp.desc())
        .offset(skip)
        .limit(limit)
    ).all()
    
    # Filter by tenant for auditor role
    if current_user.role == UserRole.auditor:
        logs = [log for log in logs if log.tenant_id == current_user.tenant_id]
    
    return [
        AuditLogResponse(
            audit_id=log.audit_id,
            tenant_id=log.tenant_id,
            user_id=log.user_id,
            order_id=log.order_id,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            changes=log.changes,
            ip_address=log.ip_address,
            timestamp=log.timestamp.isoformat()
        )
        for log in logs
    ]


@router.get("/orders/{order_id}/history", response_model=List[AuditLogResponse])
async def get_order_history(
    order_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Get complete history of changes for an order"""
    logs = session.exec(
        select(AuditLog)
        .where(AuditLog.order_id == order_id)
        .order_by(AuditLog.timestamp.asc())
    ).all()
    
    if not logs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    # Verify tenant access
    if current_user.tenant_id != logs[0].tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    return [
        AuditLogResponse(
            audit_id=log.audit_id,
            tenant_id=log.tenant_id,
            user_id=log.user_id,
            order_id=log.order_id,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            changes=log.changes,
            ip_address=log.ip_address,
            timestamp=log.timestamp.isoformat()
        )
        for log in logs
    ]


@router.get("/summary", response_model=dict)
async def get_audit_summary(
    current_user: User = Depends(require_role(UserRole.admin, UserRole.auditor)),
    session: Session = Depends(get_session),
):
    """Get audit summary statistics"""
    from sqlalchemy import func
    
    # Get all logs for tenant (or all if admin)
    query = select(AuditLog)
    if current_user.role == UserRole.auditor:
        query = query.where(AuditLog.tenant_id == current_user.tenant_id)
    
    all_logs = session.exec(query).all()
    
    # Count by action
    action_counts = {}
    for log in all_logs:
        action_counts[log.action] = action_counts.get(log.action, 0) + 1
    
    # Count by entity type
    entity_counts = {}
    for log in all_logs:
        entity_counts[log.entity_type] = entity_counts.get(log.entity_type, 0) + 1
    
    return {
        "total_events": len(all_logs),
        "actions": action_counts,
        "entities": entity_counts,
        "earliest_event": min((log.timestamp.isoformat() for log in all_logs), default=None),
        "latest_event": max((log.timestamp.isoformat() for log in all_logs), default=None)
    }
