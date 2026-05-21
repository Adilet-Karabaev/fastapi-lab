"""Supplier and purchase order workflow endpoints."""
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlmodel import Session, select

from auth_utils import get_current_user, require_role
from database import get_session
from email_service import enqueue_email
from models import AuditLog, Order, OrderLine, OrderStatus, Product, Supplier, User, UserRole

router = APIRouter(prefix="/suppliers", tags=["suppliers"])


class SupplierCreate(BaseModel):
    tenant_id: int
    name: str = Field(..., min_length=1, max_length=200)
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = Field(None, max_length=255)


class SupplierUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = Field(None, max_length=255)
    active: Optional[bool] = None


class SupplierResponse(BaseModel):
    supplier_id: int
    tenant_id: int
    name: str
    contact_email: Optional[str]
    contact_phone: Optional[str]
    address: Optional[str]
    active: bool
    created_at: str


class PurchaseOrderLineCreate(BaseModel):
    product_id: int
    quantity: float = Field(..., gt=0)
    unit_price: float = Field(..., gt=0)


class PurchaseOrderCreate(BaseModel):
    tenant_id: int
    location_id: int
    lines: List[PurchaseOrderLineCreate] = Field(..., min_length=1)
    notes: Optional[str] = None


class PurchaseOrderResponse(BaseModel):
    order_id: int
    supplier_id: int
    tenant_id: int
    location_id: int
    status: str
    total_amount: float
    created_at: str


def supplier_response(supplier: Supplier) -> SupplierResponse:
    return SupplierResponse(
        supplier_id=supplier.supplier_id,
        tenant_id=supplier.tenant_id,
        name=supplier.name,
        contact_email=supplier.contact_email,
        contact_phone=supplier.contact_phone,
        address=supplier.address,
        active=supplier.active,
        created_at=supplier.created_at.isoformat(),
    )


@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
async def create_supplier(
    payload: SupplierCreate,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.tenant_manager)),
    session: Session = Depends(get_session),
):
    if current_user.tenant_id != payload.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

    supplier = Supplier(
        tenant_id=payload.tenant_id,
        name=payload.name,
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone,
        address=payload.address,
    )
    session.add(supplier)
    session.commit()
    session.refresh(supplier)
    return supplier_response(supplier)


@router.get("", response_model=List[SupplierResponse])
async def list_suppliers(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    suppliers = session.exec(
        select(Supplier).where(Supplier.tenant_id == current_user.tenant_id, Supplier.active == True)
    ).all()
    return [supplier_response(supplier) for supplier in suppliers]


@router.get("/{supplier_id}", response_model=SupplierResponse)
async def get_supplier(
    supplier_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    supplier = session.get(Supplier, supplier_id)
    if not supplier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")
    if supplier.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    return supplier_response(supplier)


@router.patch("/{supplier_id}", response_model=SupplierResponse)
async def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.tenant_manager)),
    session: Session = Depends(get_session),
):
    supplier = session.get(Supplier, supplier_id)
    if not supplier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")
    if supplier.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, field, value)
    session.add(supplier)
    session.commit()
    session.refresh(supplier)
    return supplier_response(supplier)


@router.post("/{supplier_id}/purchase-orders", response_model=PurchaseOrderResponse, status_code=status.HTTP_201_CREATED)
async def create_purchase_order(
    supplier_id: int,
    payload: PurchaseOrderCreate,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.tenant_manager, UserRole.warehouse_operator)),
    session: Session = Depends(get_session),
):
    """Create a purchase order for a supplier and queue supplier confirmation email."""
    if current_user.tenant_id != payload.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

    supplier = session.get(Supplier, supplier_id)
    if not supplier or supplier.tenant_id != payload.tenant_id or not supplier.active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")

    total = sum(line.quantity * line.unit_price for line in payload.lines)
    order = Order(
        tenant_id=payload.tenant_id,
        location_id=payload.location_id,
        order_type="purchase",
        status=OrderStatus.pending,
        total_amount=total,
        notes=payload.notes,
    )
    session.add(order)
    session.flush()

    for line in payload.lines:
        product = session.get(Product, line.product_id)
        if not product or product.tenant_id != payload.tenant_id:
            session.rollback()
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Product {line.product_id} not found")
        if product.supplier_id and product.supplier_id != supplier_id:
            session.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Product {line.product_id} belongs to another supplier")
        session.add(
            OrderLine(
                order_id=order.order_id,
                product_id=line.product_id,
                quantity=line.quantity,
                unit_price=line.unit_price,
                line_total=line.quantity * line.unit_price,
            )
        )

    session.add(
        AuditLog(
            tenant_id=payload.tenant_id,
            user_id=current_user.user_id,
            order_id=order.order_id,
            action="CREATE",
            entity_type="PurchaseOrder",
            entity_id=order.order_id,
            changes={"supplier_id": supplier_id, "total_amount": total},
        )
    )
    session.commit()
    session.refresh(order)

    if supplier.contact_email:
        enqueue_email(
            to_email=supplier.contact_email,
            subject=f"LeanStock purchase order #{order.order_id}",
            body=f"Purchase order #{order.order_id} was created for {total}. Please confirm availability.",
            event_type="purchase_order.confirmation",
        )

    return PurchaseOrderResponse(
        order_id=order.order_id,
        supplier_id=supplier_id,
        tenant_id=order.tenant_id,
        location_id=order.location_id,
        status=order.status.value,
        total_amount=order.total_amount,
        created_at=order.created_at.isoformat(),
    )
