"""LeanStock Database Models using SQLModel ORM"""
from datetime import datetime
from typing import Optional
from enum import Enum

from sqlmodel import Field, SQLModel, Relationship, Column
from sqlalchemy import Enum as SAEnum
from sqlalchemy.types import JSON


# ================ ENUMS ================

class UserRole(str, Enum):
    """User roles for RBAC"""
    admin = 'admin'
    tenant_manager = 'tenant_manager'
    warehouse_operator = 'warehouse_operator'
    sales_agent = 'sales_agent'
    auditor = 'auditor'


class ProductCategory(str, Enum):
    """Product categories for inventory classification"""
    raw_material = 'raw_material'
    finished_goods = 'finished_goods'
    consumable = 'consumable'
    spare_part = 'spare_part'


class OrderStatus(str, Enum):
    """Order workflow states"""
    draft = 'draft'
    pending = 'pending'
    approved = 'approved'
    reserved = 'reserved'
    completed = 'completed'
    cancelled = 'cancelled'


# ================ CORE MODELS ================

class Tenant(SQLModel, table=True):
    """Multi-tenant organization container"""
    tenant_id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, max_length=120)
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    active: bool = Field(default=True, index=True)

    # Relationships
    locations: list['WarehouseLocation'] = Relationship(back_populates='tenant')
    users: list['User'] = Relationship(back_populates='tenant')
    products: list['Product'] = Relationship(back_populates='tenant')
    suppliers: list['Supplier'] = Relationship(back_populates='tenant')
    orders: list['Order'] = Relationship(back_populates='tenant')
    audit_logs: list['AuditLog'] = Relationship(back_populates='tenant')


class WarehouseLocation(SQLModel, table=True):
    """Warehouse or storage locations within a tenant"""
    location_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    name: str = Field(max_length=100)
    address: str = Field(max_length=255)
    active: bool = Field(default=True, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    tenant: Optional[Tenant] = Relationship(back_populates='locations')
    inventory_items: list['InventoryItem'] = Relationship(back_populates='location')
    orders: list['Order'] = Relationship(back_populates='location')


class User(SQLModel, table=True):
    """User accounts with role-based access control"""
    user_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    email: str = Field(index=True, max_length=254, unique=True)
    hashed_password: str
    full_name: Optional[str] = Field(default=None, max_length=255)
    role: UserRole = Field(sa_column=Column(SAEnum(UserRole)), default=UserRole.sales_agent)
    is_active: bool = Field(default=True, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    last_login: Optional[datetime] = None

    # Relationships
    tenant: Optional[Tenant] = Relationship(back_populates='users')
    refresh_tokens: list['RefreshToken'] = Relationship(back_populates='user')
    audit_logs: list['AuditLog'] = Relationship(back_populates='user')


class Supplier(SQLModel, table=True):
    """Supplier information for purchase orders"""
    supplier_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    name: str = Field(max_length=200)
    contact_email: Optional[str] = Field(default=None, max_length=254)
    contact_phone: Optional[str] = Field(default=None, max_length=50)
    address: Optional[str] = Field(default=None, max_length=255)
    active: bool = Field(default=True, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    tenant: Optional[Tenant] = Relationship(back_populates='suppliers')
    products: list['Product'] = Relationship(back_populates='supplier')


class Product(SQLModel, table=True):
    """Product catalog - SKU management"""
    product_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    supplier_id: Optional[int] = Field(default=None, foreign_key='supplier.supplier_id')
    sku: str = Field(max_length=64)
    name: str = Field(max_length=200)
    category: ProductCategory = Field(sa_column=Column(SAEnum(ProductCategory)))
    unit_price: float = Field(gt=0)
    unit_of_measure: str = Field(max_length=50)
    active: bool = Field(default=True, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    tenant: Optional[Tenant] = Relationship(back_populates='products')
    supplier: Optional[Supplier] = Relationship(back_populates='products')
    inventory_items: list['InventoryItem'] = Relationship(back_populates='product')
    order_lines: list['OrderLine'] = Relationship(back_populates='product')


class InventoryItem(SQLModel, table=True):
    """Inventory tracking at location + product level"""
    inventory_item_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    location_id: int = Field(foreign_key='warehouselocation.location_id', index=True)
    product_id: int = Field(foreign_key='product.product_id', index=True)
    
    # Quantities: on_hand = physical inventory, reserved = committed but not yet fulfilled
    on_hand_quantity: float = Field(default=0.0, ge=0)
    reserved_quantity: float = Field(default=0.0, ge=0)
    
    # Dead stock tracking
    last_received_at: Optional[datetime] = None
    days_in_inventory: int = Field(default=0, ge=0)
    
    # Decay tracking
    discount_percentage: float = Field(default=0.0, ge=0.0, le=100.0)
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    tenant: Optional[Tenant] = Relationship()
    location: Optional[WarehouseLocation] = Relationship(back_populates='inventory_items')
    product: Optional[Product] = Relationship(back_populates='inventory_items')
    transactions: list['InventoryTransaction'] = Relationship(back_populates='inventory_item')


class InventoryTransaction(SQLModel, table=True):
    """Immutable transaction log for all inventory changes"""
    transaction_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    inventory_item_id: int = Field(foreign_key='inventoryitem.inventory_item_id', index=True)
    user_id: Optional[int] = Field(default=None, foreign_key='user.user_id')
    
    # Transaction details
    transaction_type: str = Field(max_length=50)  # RECEIPT, SALE, ADJUSTMENT, TRANSFER, DECAY
    quantity_change: float
    previous_quantity: float
    new_quantity: float
    
    # Reference tracking
    reference_id: Optional[int] = None  # Links to Order, etc.
    reference_type: Optional[str] = None  # 'order', 'purchase', 'adjustment'
    notes: Optional[str] = None
    
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)

    # Relationships
    tenant: Optional[Tenant] = Relationship()
    inventory_item: Optional[InventoryItem] = Relationship(back_populates='transactions')
    user: Optional[User] = Relationship()


class Order(SQLModel, table=True):
    """Sales and purchase orders"""
    order_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    location_id: int = Field(foreign_key='warehouselocation.location_id', index=True)
    
    order_type: str = Field(max_length=50)  # 'sales' or 'purchase'
    status: OrderStatus = Field(sa_column=Column(SAEnum(OrderStatus)), default=OrderStatus.draft)
    total_amount: float = Field(default=0.0, ge=0)
    
    notes: Optional[str] = None
    reserved_expires_at: Optional[datetime] = Field(default=None, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    tenant: Optional[Tenant] = Relationship(back_populates='orders')
    location: Optional[WarehouseLocation] = Relationship(back_populates='orders')
    order_lines: list['OrderLine'] = Relationship(back_populates='order')
    audit_logs: list['AuditLog'] = Relationship(back_populates='order')


class OrderLine(SQLModel, table=True):
    """Individual line items in an order"""
    order_line_id: Optional[int] = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key='order.order_id', index=True)
    product_id: int = Field(foreign_key='product.product_id', index=True)
    
    quantity: float = Field(gt=0)
    unit_price: float = Field(gt=0)
    line_total: float = Field(gt=0)
    
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    order: Optional[Order] = Relationship(back_populates='order_lines')
    product: Optional[Product] = Relationship(back_populates='order_lines')


class RefreshToken(SQLModel, table=True):
    """Refresh token revocation list for security"""
    token_id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key='user.user_id', index=True)
    token_hash: str = Field(unique=True, index=True)
    expires_at: datetime = Field(index=True)
    revoked: bool = Field(default=False, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    user: Optional[User] = Relationship(back_populates='refresh_tokens')


class EmailVerificationToken(SQLModel, table=True):
    """One-time token used to activate a newly registered account."""
    token_id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key='user.user_id', index=True)
    token_hash: str = Field(unique=True, index=True)
    expires_at: datetime = Field(index=True)
    used: bool = Field(default=False, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PasswordResetToken(SQLModel, table=True):
    """One-time token used for password reset by email."""
    token_id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key='user.user_id', index=True)
    token_hash: str = Field(unique=True, index=True)
    expires_at: datetime = Field(index=True)
    used: bool = Field(default=False, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class AuditLog(SQLModel, table=True):
    """Immutable audit trail for compliance"""
    audit_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    user_id: Optional[int] = Field(default=None, foreign_key='user.user_id')
    order_id: Optional[int] = Field(default=None, foreign_key='order.order_id')
    
    action: str = Field(max_length=100)  # 'CREATE', 'UPDATE', 'DELETE'
    entity_type: str = Field(max_length=100)  # 'Order', 'InventoryItem'
    entity_id: int
    
    changes: Optional[dict] = Field(sa_column=Column(JSON), default={})
    ip_address: Optional[str] = Field(max_length=50)
    
    timestamp: datetime = Field(default_factory=datetime.utcnow, index=True)

    # Relationships
    tenant: Optional[Tenant] = Relationship(back_populates='audit_logs')
    user: Optional[User] = Relationship(back_populates='audit_logs')
    order: Optional[Order] = Relationship(back_populates='audit_logs')
