"""Order management with stock reservation and fulfillment"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlmodel import Session, select
from auth_utils import get_current_user, require_role
from config import settings
from database import get_session
from models import (
    Order, OrderLine, OrderStatus, InventoryItem, Product,
    User, UserRole, AuditLog, InventoryTransaction
)
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timedelta

try:
    from redis import Redis
except ImportError:
    Redis = None

router = APIRouter(prefix="/orders", tags=["orders"])

RESERVATION_TTL_SECONDS = 15 * 60


def _redis_client():
    if Redis is None:
        return None
    try:
        client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        client.ping()
        return client
    except Exception:
        return None


def _acquire_order_lock(order_id: int) -> tuple[object, str | None]:
    """Use Redis as a short checkout mutex when Redis is available."""
    client = _redis_client()
    if client is None:
        return None, None
    lock_key = f"leanstock:order-lock:{order_id}"
    acquired = client.set(lock_key, "1", nx=True, ex=30)
    if not acquired:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order is already being processed. Please retry.",
        )
    return client, lock_key


def _release_order_lock(client: object, lock_key: str | None) -> None:
    if client is not None and lock_key:
        client.delete(lock_key)


class OrderLineItem(BaseModel):
    product_id: int
    quantity: float = Field(..., gt=0)
    unit_price: float = Field(..., gt=0)


class OrderCreate(BaseModel):
    tenant_id: int
    location_id: int
    order_type: str = Field(..., pattern="^(sales|purchase)$")
    lines: List[OrderLineItem] = Field(..., min_length=1)
    notes: Optional[str] = None


class OrderResponse(BaseModel):
    order_id: int
    tenant_id: int
    location_id: int
    order_type: str
    status: str
    total_amount: float
    created_at: str


class OrderLineResponse(BaseModel):
    order_line_id: int
    product_id: int
    quantity: float
    unit_price: float
    line_total: float


class ReservationRequest(BaseModel):
    product_id: int
    quantity: float = Field(..., gt=0)


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    payload: OrderCreate,
    current_user: User = Depends(require_role(UserRole.sales_agent, UserRole.admin)),
    session: Session = Depends(get_session),
):
    """Create a new order"""
    # Verify tenant access
    if current_user.role == UserRole.sales_agent and current_user.tenant_id != payload.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    # Calculate total
    total = sum(line.quantity * line.unit_price for line in payload.lines)
    
    # Create order
    order = Order(
        tenant_id=payload.tenant_id,
        location_id=payload.location_id,
        order_type=payload.order_type,
        status=OrderStatus.draft,
        total_amount=total,
        notes=payload.notes
    )
    session.add(order)
    session.flush()
    
    # Create order lines
    for line in payload.lines:
        product = session.get(Product, line.product_id)
        if not product:
            session.rollback()
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Product {line.product_id} not found")
        
        order_line = OrderLine(
            order_id=order.order_id,
            product_id=line.product_id,
            quantity=line.quantity,
            unit_price=line.unit_price,
            line_total=line.quantity * line.unit_price
        )
        session.add(order_line)
    
    session.commit()
    session.refresh(order)
    
    # Audit log
    audit = AuditLog(
        tenant_id=payload.tenant_id,
        user_id=current_user.user_id,
        order_id=order.order_id,
        action="CREATE",
        entity_type="Order",
        entity_id=order.order_id,
        changes={
            "order_type": payload.order_type,
            "total_amount": total,
            "lines_count": len(payload.lines)
        }
    )
    session.add(audit)
    session.commit()
    
    return OrderResponse(
        order_id=order.order_id,
        tenant_id=order.tenant_id,
        location_id=order.location_id,
        order_type=order.order_type,
        status=order.status.value,
        total_amount=order.total_amount,
        created_at=order.created_at.isoformat()
    )


@router.post("/{order_id}/reserve", response_model=dict, status_code=status.HTTP_200_OK)
async def reserve_stock(
    order_id: int,
    current_user: User = Depends(require_role(UserRole.sales_agent, UserRole.admin)),
    session: Session = Depends(get_session),
):
    """
    Reserve stock for all lines in an order using atomic operation.
    COMPLEXITY_REQ_2: Atomic inventory reservation preventing overselling
    """
    lock_client, lock_key = _acquire_order_lock(order_id)
    try:
        order = session.get(Order, order_id)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)

        # Verify tenant and status
        if current_user.tenant_id != order.tenant_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

        if order.status != OrderStatus.draft:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot reserve for order in {order.status.value} status"
            )

        # Check availability and lock rows for all items
        items_to_reserve = []
        for line in order.order_lines:
            inventory = session.exec(
                select(InventoryItem)
                .where(
                    InventoryItem.product_id == line.product_id,
                    InventoryItem.location_id == order.location_id
                )
                .with_for_update()
            ).first()

            if not inventory:
                session.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Product {line.product_id} not available at location"
                )

            available = inventory.on_hand_quantity - inventory.reserved_quantity
            if available < line.quantity:
                session.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Insufficient stock for product {line.product_id}. Available: {available}, Requested: {line.quantity}"
                )

            items_to_reserve.append((inventory, line.quantity))

        # All checks passed, execute reservation
        for inventory, quantity in items_to_reserve:
            inventory.reserved_quantity += quantity
            session.add(inventory)

        # Update order status with a TTL so the release job can free stale reservations.
        order.status = OrderStatus.reserved
        order.reserved_expires_at = datetime.utcnow() + timedelta(seconds=RESERVATION_TTL_SECONDS)
        order.updated_at = datetime.utcnow()
        session.add(order)
        session.commit()

        # Audit log
        audit = AuditLog(
            tenant_id=order.tenant_id,
            user_id=current_user.user_id,
            order_id=order.order_id,
            action="UPDATE",
            entity_type="Order",
            entity_id=order.order_id,
            changes={
                "status": (OrderStatus.draft.value, OrderStatus.reserved.value),
                "reserved_expires_at": order.reserved_expires_at.isoformat(),
            }
        )
        session.add(audit)
        session.commit()

        return {
            "status": "reserved",
            "order_id": order.order_id,
            "reservation_ttl_seconds": RESERVATION_TTL_SECONDS,
            "reserved_expires_at": order.reserved_expires_at.isoformat(),
        }
    finally:
        _release_order_lock(lock_client, lock_key)


@router.post("/{order_id}/complete", response_model=dict, status_code=status.HTTP_200_OK)
async def complete_order(
    order_id: int,
    current_user: User = Depends(require_role(UserRole.sales_agent, UserRole.admin)),
    session: Session = Depends(get_session),
):
    """
    Complete an order and fulfill from reserved stock.
    COMPLEXITY_REQ_2: Atomic fulfillment with inventory deduction
    """
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    if current_user.tenant_id != order.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    if order.status != OrderStatus.reserved:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only reserved orders can be completed"
        )

    if order.reserved_expires_at and order.reserved_expires_at < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Reservation expired. Release and reserve the order again.",
        )
    
    # Fulfill each line
    for line in order.order_lines:
        inventory = session.exec(
            select(InventoryItem)
            .where(
                InventoryItem.product_id == line.product_id,
                InventoryItem.location_id == order.location_id
            )
            .with_for_update()
        ).first()
        
        # Move from reserved to committed (on_hand reduction)
        inventory.on_hand_quantity -= line.quantity
        inventory.reserved_quantity -= line.quantity
        session.add(inventory)
        
        # Create transaction record
        tx = InventoryTransaction(
            tenant_id=order.tenant_id,
            inventory_item_id=inventory.inventory_item_id,
            user_id=current_user.user_id,
            transaction_type="SALE",
            quantity_change=-line.quantity,
            previous_quantity=inventory.on_hand_quantity + line.quantity,
            new_quantity=inventory.on_hand_quantity,
            reference_id=order.order_id,
            reference_type="order",
            notes=f"Order {order.order_id} completed"
        )
        session.add(tx)
    
    # Update order status
    order.status = OrderStatus.completed
    order.reserved_expires_at = None
    order.updated_at = datetime.utcnow()
    session.add(order)
    session.commit()
    
    # Audit
    audit = AuditLog(
        tenant_id=order.tenant_id,
        user_id=current_user.user_id,
        order_id=order.order_id,
        action="UPDATE",
        entity_type="Order",
        entity_id=order.order_id,
        changes={"status": (OrderStatus.reserved.value, OrderStatus.completed.value)}
    )
    session.add(audit)
    session.commit()
    
    return {"status": "completed", "order_id": order.order_id}


@router.post("/{order_id}/cancel", response_model=dict, status_code=status.HTTP_200_OK)
async def cancel_order(
    order_id: int,
    current_user: User = Depends(require_role(UserRole.sales_agent, UserRole.admin)),
    session: Session = Depends(get_session),
):
    """Cancel an order and release reservations"""
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    if current_user.tenant_id != order.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    if order.status == OrderStatus.completed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot cancel completed orders"
        )
    
    # Release reservations
    if order.status == OrderStatus.reserved:
        for line in order.order_lines:
            inventory = session.exec(
                select(InventoryItem)
                .where(
                    InventoryItem.product_id == line.product_id,
                    InventoryItem.location_id == order.location_id
                )
                .with_for_update()
            ).first()
            
            if inventory:
                inventory.reserved_quantity -= line.quantity
                session.add(inventory)
    
    previous_status = order.status.value
    order.status = OrderStatus.cancelled
    order.reserved_expires_at = None
    order.updated_at = datetime.utcnow()
    session.add(order)
    session.commit()
    
    audit = AuditLog(
        tenant_id=order.tenant_id,
        user_id=current_user.user_id,
        order_id=order.order_id,
        action="UPDATE",
        entity_type="Order",
        entity_id=order.order_id,
        changes={"status": (previous_status, OrderStatus.cancelled.value)}
    )
    session.add(audit)
    session.commit()
    
    return {"status": "cancelled", "order_id": order.order_id}


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Get order details"""
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    if current_user.tenant_id != order.tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    return OrderResponse(
        order_id=order.order_id,
        tenant_id=order.tenant_id,
        location_id=order.location_id,
        order_type=order.order_type,
        status=order.status.value,
        total_amount=order.total_amount,
        created_at=order.created_at.isoformat()
    )


@router.get("/{order_id}/lines", response_model=List[OrderLineResponse])
async def get_order_lines(
    order_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Get all line items for an order"""
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    if current_user.tenant_id != order.tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    return [
        OrderLineResponse(
            order_line_id=line.order_line_id,
            product_id=line.product_id,
            quantity=line.quantity,
            unit_price=line.unit_price,
            line_total=line.line_total
        )
        for line in order.order_lines
    ]
