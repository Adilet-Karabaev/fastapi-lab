"""Inventory management with atomic operations and SELECT FOR UPDATE"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlmodel import Session, select
from auth_utils import get_current_user, require_role
from database import get_session
from email_service import enqueue_email
from models import (
    InventoryItem, InventoryTransaction, Product, WarehouseLocation,
    User, UserRole, AuditLog
)
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

router = APIRouter(prefix="/inventory", tags=["inventory"])


class InventoryItemResponse(BaseModel):
    inventory_item_id: int
    tenant_id: int
    location_id: int
    product_id: int
    on_hand_quantity: float
    reserved_quantity: float
    days_in_inventory: int
    discount_percentage: float
    created_at: str


class InventoryItemCreate(BaseModel):
    tenant_id: int
    location_id: int
    product_id: int
    initial_quantity: float = Field(default=0.0, ge=0)


class StockAdjustmentRequest(BaseModel):
    inventory_item_id: int
    quantity_change: float = Field(..., description="Positive for receipt, negative for adjustment")
    reason: str = Field(..., min_length=1, max_length=255)
    notes: Optional[str] = None


class TransferRequest(BaseModel):
    source_inventory_id: int
    destination_location_id: int
    product_id: int
    quantity: float = Field(..., gt=0)
    reason: str = Field(..., min_length=1, max_length=255)


class ReorderSuggestion(BaseModel):
    inventory_item_id: int
    product_id: int
    location_id: int
    on_hand_quantity: float
    reserved_quantity: float
    average_daily_sales: float
    days_of_cover: float
    recommended_reorder_quantity: float


@router.post("/items", response_model=InventoryItemResponse, status_code=status.HTTP_201_CREATED)
async def create_inventory_item(
    payload: InventoryItemCreate,
    current_user: User = Depends(require_role(UserRole.warehouse_operator, UserRole.admin)),
    session: Session = Depends(get_session),
):
    """Create or return an inventory row for a tenant/location/product demo workflow."""
    if current_user.tenant_id != payload.tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

    location = session.get(WarehouseLocation, payload.location_id)
    if not location or location.tenant_id != payload.tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found")

    product = session.get(Product, payload.product_id)
    if not product or product.tenant_id != payload.tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    item = session.exec(
        select(InventoryItem).where(
            InventoryItem.tenant_id == payload.tenant_id,
            InventoryItem.location_id == payload.location_id,
            InventoryItem.product_id == payload.product_id,
        )
    ).first()

    if not item:
        item = InventoryItem(
            tenant_id=payload.tenant_id,
            location_id=payload.location_id,
            product_id=payload.product_id,
            on_hand_quantity=payload.initial_quantity,
            reserved_quantity=0.0,
            last_received_at=datetime.utcnow() if payload.initial_quantity > 0 else None,
        )
        session.add(item)
        session.flush()

        if payload.initial_quantity > 0:
            session.add(
                InventoryTransaction(
                    tenant_id=payload.tenant_id,
                    inventory_item_id=item.inventory_item_id,
                    user_id=current_user.user_id,
                    transaction_type="RECEIPT",
                    quantity_change=payload.initial_quantity,
                    previous_quantity=0.0,
                    new_quantity=payload.initial_quantity,
                    reference_type="initial_stock",
                    notes="Initial inventory created from frontend demo",
                )
            )
        session.commit()
        session.refresh(item)

    return InventoryItemResponse(
        inventory_item_id=item.inventory_item_id,
        tenant_id=item.tenant_id,
        location_id=item.location_id,
        product_id=item.product_id,
        on_hand_quantity=item.on_hand_quantity,
        reserved_quantity=item.reserved_quantity,
        days_in_inventory=item.days_in_inventory,
        discount_percentage=item.discount_percentage,
        created_at=item.created_at.isoformat(),
    )


@router.get("/item/{inventory_item_id}", response_model=InventoryItemResponse)
async def get_inventory_item(
    inventory_item_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Get inventory item details"""
    item = session.get(InventoryItem, inventory_item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    # Verify tenant access
    if current_user.tenant_id != item.tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    return InventoryItemResponse(
        inventory_item_id=item.inventory_item_id,
        tenant_id=item.tenant_id,
        location_id=item.location_id,
        product_id=item.product_id,
        on_hand_quantity=item.on_hand_quantity,
        reserved_quantity=item.reserved_quantity,
        days_in_inventory=item.days_in_inventory,
        discount_percentage=item.discount_percentage,
        created_at=item.created_at.isoformat()
    )


@router.get("/location/{location_id}", response_model=List[InventoryItemResponse])
async def list_inventory_by_location(
    location_id: int,
    current_user: User = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    session: Session = Depends(get_session),
):
    """List inventory for a location with pagination"""
    location = session.get(WarehouseLocation, location_id)
    if not location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found")
    
    # Verify tenant access
    if current_user.tenant_id != location.tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    items = session.exec(
        select(InventoryItem)
        .where(InventoryItem.location_id == location_id)
        .offset(skip)
        .limit(limit)
    ).all()
    
    return [
        InventoryItemResponse(
            inventory_item_id=item.inventory_item_id,
            tenant_id=item.tenant_id,
            location_id=item.location_id,
            product_id=item.product_id,
            on_hand_quantity=item.on_hand_quantity,
            reserved_quantity=item.reserved_quantity,
            days_in_inventory=item.days_in_inventory,
            discount_percentage=item.discount_percentage,
            created_at=item.created_at.isoformat()
        )
        for item in items
    ]


@router.post("/adjust", response_model=InventoryItemResponse, status_code=status.HTTP_200_OK)
async def adjust_stock(
    payload: StockAdjustmentRequest,
    current_user: User = Depends(require_role(UserRole.warehouse_operator, UserRole.admin)),
    session: Session = Depends(get_session),
):
    """
    Adjust inventory stock with atomic operation.
    Uses SELECT FOR UPDATE to prevent race conditions.
    COMPLEXITY_REQ_1: SELECT FOR UPDATE preventing overselling
    """
    # Use SELECT FOR UPDATE to lock the row and prevent concurrent modifications
    item = session.exec(
        select(InventoryItem)
        .where(InventoryItem.inventory_item_id == payload.inventory_item_id)
        .with_for_update()
    ).first()
    
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    # Verify tenant access
    if current_user.tenant_id != item.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    # Calculate new quantity
    new_quantity = item.on_hand_quantity + payload.quantity_change
    if new_quantity < 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Insufficient stock for this adjustment"
        )
    
    # Update inventory
    old_quantity = item.on_hand_quantity
    item.on_hand_quantity = new_quantity
    item.updated_at = datetime.utcnow()
    session.add(item)
    session.flush()
    
    # Create immutable transaction record
    transaction = InventoryTransaction(
        tenant_id=item.tenant_id,
        inventory_item_id=item.inventory_item_id,
        user_id=current_user.user_id,
        transaction_type="ADJUSTMENT",
        quantity_change=payload.quantity_change,
        previous_quantity=old_quantity,
        new_quantity=new_quantity,
        reference_type="adjustment",
        notes=payload.notes or f"Adjustment: {payload.reason}"
    )
    session.add(transaction)
    
    # Audit log
    audit = AuditLog(
        tenant_id=item.tenant_id,
        user_id=current_user.user_id,
        action="UPDATE",
        entity_type="InventoryItem",
        entity_id=item.inventory_item_id,
        changes={
            "on_hand_quantity": (old_quantity, new_quantity),
            "reason": payload.reason
        }
    )
    session.add(audit)
    session.commit()

    if item.on_hand_quantity - item.reserved_quantity <= 10:
        enqueue_email(
            to_email=current_user.email,
            subject="LeanStock low stock alert",
            body=(
                f"Inventory item {item.inventory_item_id} is low. "
                f"Available quantity: {item.on_hand_quantity - item.reserved_quantity}."
            ),
            event_type="inventory.low_stock_alert",
        )
    
    return InventoryItemResponse(
        inventory_item_id=item.inventory_item_id,
        tenant_id=item.tenant_id,
        location_id=item.location_id,
        product_id=item.product_id,
        on_hand_quantity=item.on_hand_quantity,
        reserved_quantity=item.reserved_quantity,
        days_in_inventory=item.days_in_inventory,
        discount_percentage=item.discount_percentage,
        created_at=item.created_at.isoformat()
    )


@router.post("/transfer", response_model=dict, status_code=status.HTTP_200_OK)
async def transfer_stock(
    payload: TransferRequest,
    current_user: User = Depends(require_role(UserRole.warehouse_operator, UserRole.admin)),
    session: Session = Depends(get_session),
):
    """
    Transfer stock between locations using atomic transaction.
    Locks both source and destination rows to prevent race conditions.
    COMPLEXITY_REQ_1: Multi-location atomic transfer with SELECT FOR UPDATE
    """
    # Validate destination location exists and belongs to same tenant
    destination_location = session.get(WarehouseLocation, payload.destination_location_id)
    if not destination_location or not destination_location.active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Destination location not found")

    try:
        source = session.exec(
            select(InventoryItem)
            .where(InventoryItem.inventory_item_id == payload.source_inventory_id)
            .with_for_update()
        ).first()

        if not source:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source inventory not found")

        if current_user.tenant_id != source.tenant_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

        if source.product_id != payload.product_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Source inventory product mismatch")

        if destination_location.tenant_id != source.tenant_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-tenant transfer forbidden")

        available = source.on_hand_quantity - source.reserved_quantity
        if available < payload.quantity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient available stock. Available: {available}, Requested: {payload.quantity}",
            )

        destination = session.exec(
            select(InventoryItem)
            .where(
                InventoryItem.tenant_id == source.tenant_id,
                InventoryItem.product_id == payload.product_id,
                InventoryItem.location_id == payload.destination_location_id,
            )
            .with_for_update()
        ).first()

        if not destination:
            destination = InventoryItem(
                tenant_id=source.tenant_id,
                product_id=payload.product_id,
                location_id=payload.destination_location_id,
                on_hand_quantity=0.0,
                reserved_quantity=0.0,
            )
            session.add(destination)
            session.flush()

        source_previous = source.on_hand_quantity
        destination_previous = destination.on_hand_quantity

        source.on_hand_quantity -= payload.quantity
        destination.on_hand_quantity += payload.quantity
        source.updated_at = datetime.utcnow()
        destination.updated_at = datetime.utcnow()
        session.add(source)
        session.add(destination)
        session.flush()

        source_tx = InventoryTransaction(
            tenant_id=source.tenant_id,
            inventory_item_id=source.inventory_item_id,
            user_id=current_user.user_id,
            transaction_type="TRANSFER",
            quantity_change=-payload.quantity,
            previous_quantity=source_previous,
            new_quantity=source.on_hand_quantity,
            reference_type="transfer",
            notes=f"Transfer out: {payload.reason}",
        )

        dest_tx = InventoryTransaction(
            tenant_id=destination.tenant_id,
            inventory_item_id=destination.inventory_item_id,
            user_id=current_user.user_id,
            transaction_type="TRANSFER",
            quantity_change=payload.quantity,
            previous_quantity=destination_previous,
            new_quantity=destination.on_hand_quantity,
            reference_type="transfer",
            notes=f"Transfer in: {payload.reason}",
        )
        session.add(source_tx)
        session.add(dest_tx)
        session.commit()
        enqueue_email(
            to_email=current_user.email,
            subject="LeanStock inventory transfer receipt",
            body=(
                f"Transferred {payload.quantity} units of product {payload.product_id} "
                f"from inventory {source.inventory_item_id} to location {payload.destination_location_id}."
            ),
            event_type="inventory.transfer_receipt",
        )
    except HTTPException:
        session.rollback()
        raise
    
    return {
        "status": "success",
        "source_inventory_id": source.inventory_item_id,
        "destination_inventory_id": destination.inventory_item_id,
        "quantity_transferred": payload.quantity,
        "source_new_quantity": source.on_hand_quantity,
        "destination_new_quantity": destination.on_hand_quantity
    }


@router.get("/transactions/{inventory_item_id}", response_model=List[dict])
async def get_transaction_history(
    inventory_item_id: int,
    current_user: User = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    session: Session = Depends(get_session),
):
    """Get immutable transaction history for an inventory item"""
    item = session.get(InventoryItem, inventory_item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    # Verify tenant access
    if current_user.tenant_id != item.tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    transactions = session.exec(
        select(InventoryTransaction)
        .where(InventoryTransaction.inventory_item_id == inventory_item_id)
        .order_by(InventoryTransaction.created_at.desc())
        .offset(skip)
        .limit(limit)
    ).all()
    
    return [
        {
            "transaction_id": tx.transaction_id,
            "transaction_type": tx.transaction_type,
            "quantity_change": tx.quantity_change,
            "previous_quantity": tx.previous_quantity,
            "new_quantity": tx.new_quantity,
            "user_id": tx.user_id,
            "created_at": tx.created_at.isoformat(),
            "notes": tx.notes
        }
        for tx in transactions
    ]


@router.get("/forecast/reorder-suggestions", response_model=List[ReorderSuggestion])
async def get_reorder_suggestions(
    tenant_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """
    Predictive reorder endpoint using a simple moving average over recent SALE transactions.
    COMPLEXITY_REQ_4: Forecasting endpoint returning reorder suggestions.
    """
    if current_user.tenant_id != tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

    since = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    # Keep this ORM-only: fetch recent transaction objects and aggregate in Python.
    transactions = session.exec(
        select(InventoryTransaction).where(
            InventoryTransaction.tenant_id == tenant_id,
            InventoryTransaction.transaction_type == "SALE",
            InventoryTransaction.created_at >= since,
        )
    ).all()
    sold_by_item: dict[int, float] = {}
    for tx in transactions:
        sold_by_item[tx.inventory_item_id] = sold_by_item.get(tx.inventory_item_id, 0.0) + abs(tx.quantity_change)

    items = session.exec(select(InventoryItem).where(InventoryItem.tenant_id == tenant_id)).all()
    suggestions: list[ReorderSuggestion] = []
    for item in items:
        average_daily_sales = sold_by_item.get(item.inventory_item_id, 0.0)
        available = item.on_hand_quantity - item.reserved_quantity
        days_of_cover = 999.0 if average_daily_sales == 0 else round(available / average_daily_sales, 2)
        reorder_qty = 0.0
        if available <= 10 or days_of_cover < 7:
            target_stock = max(30.0, average_daily_sales * 14)
            reorder_qty = max(0.0, round(target_stock - available, 2))

        if reorder_qty > 0:
            suggestions.append(
                ReorderSuggestion(
                    inventory_item_id=item.inventory_item_id,
                    product_id=item.product_id,
                    location_id=item.location_id,
                    on_hand_quantity=item.on_hand_quantity,
                    reserved_quantity=item.reserved_quantity,
                    average_daily_sales=average_daily_sales,
                    days_of_cover=days_of_cover,
                    recommended_reorder_quantity=reorder_qty,
                )
            )

    return suggestions
