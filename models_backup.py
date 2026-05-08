from datetime import datetime
from typing import Optional, List, Dict
from enum import Enum


from sqlmodel import Field, SQLModel, Relationship, Column
from sqlalchemy import Enum as SAEnum
from sqlalchemy.types import JSON


class UserRole(str, Enum):
    admin = 'admin'
    tenant_manager = 'tenant_manager'
    warehouse_operator = 'warehouse_operator'
    sales_agent = 'sales_agent'
    auditor = 'auditor'


class ProductCategory(str, Enum):
    raw_material = 'raw_material'
    finished_goods = 'finished_goods'
    consumable = 'consumable'
    spare_part = 'spare_part'


class Tenant(SQLModel, table=True):
    tenant_id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, max_length=120)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    active: bool = Field(default=True)

    locations: list['WarehouseLocation'] = Relationship(back_populates='tenant')
    users: list['User'] = Relationship(back_populates='tenant')
    products: list['Product'] = Relationship(back_populates='tenant')
    orders: list['Order'] = Relationship(back_populates='tenant')
    audit_logs: list['AuditLog'] = Relationship(back_populates='tenant')


class WarehouseLocation(SQLModel, table=True):
    location_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    name: str = Field(max_length=100)
    address: str
    active: bool = Field(default=True)

    tenant: Optional[Tenant] = Relationship(back_populates='locations')
    inventory_items: list['InventoryItem'] = Relationship(back_populates='location')
    orders: list['Order'] = Relationship(back_populates='location')


class User(SQLModel, table=True):
    user_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    email: str = Field(index=True, max_length=254)
    hashed_password: str
    full_name: Optional[str] = Field(default=None, max_length=255)
    role: UserRole = Field(sa_column=Column(SAEnum(UserRole)), default=UserRole.sales_agent)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = None

    tenant: Optional[Tenant] = Relationship(back_populates='users')
    refresh_tokens: list['RefreshToken'] = Relationship(back_populates='user')
    posts: list['Post'] = Relationship(back_populates='user')


class Supplier(SQLModel, table=True):
    supplier_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    name: str = Field(max_length=200)
    contact_email: Optional[str] = Field(default=None, max_length=254)
    contact_phone: Optional[str] = Field(default=None, max_length=50)
    address: Optional[str] = None
    active: bool = Field(default=True)

    tenant: Optional[Tenant] = Relationship()
    products: list['Product'] = Relationship(back_populates='supplier')


class Product(SQLModel, table=True):
    product_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    supplier_id: Optional[int] = Field(default=None, foreign_key='supplier.supplier_id', index=True)
    sku: str = Field(index=True, max_length=64)
    name: str = Field(max_length=200)
    category: ProductCategory = Field(sa_column=Column(SAEnum(ProductCategory)))
    unit_price: float = Field(gt=0)
    unit_of_measure: str = Field(max_length=50)
    transaction_metadata: Optional[dict] = Field(sa_column=Column(JSON), default={})
    active: bool = Field(default=True)

    tenant: Optional[Tenant] = Relationship(back_populates='products')
    supplier: Optional[Supplier] = Relationship(back_populates='products')
    inventory_items: list['InventoryItem'] = Relationship(back_populates='product')
    order_lines: list['OrderLine'] = Relationship(back_populates='product')


class InventoryItem(SQLModel, table=True):
    inventory_item_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    location_id: int = Field(foreign_key='warehouselocation.location_id', index=True)
    product_id: int = Field(foreign_key='product.product_id', index=True)
    on_hand_quantity: float = Field(default=0.0, ge=0)
    reserved_quantity: float = Field(default=0.0, ge=0)
    available_quantity: float = Field(default=0.0, ge=0)  # Computed: on_hand - reserved
    last_received_at: Optional[datetime] = None
    days_in_inventory: int = Field(default=0, ge=0)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    tenant: Optional[Tenant] = Relationship()
    location: Optional[WarehouseLocation] = Relationship(back_populates='inventory_items')
    product: Optional[Product] = Relationship(back_populates='inventory_items')
    transactions: list['InventoryTransaction'] = Relationship(back_populates='inventory_item')


class InventoryTransaction(SQLModel, table=True):
    transaction_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    inventory_item_id: int = Field(foreign_key='inventoryitem.inventory_item_id', index=True)
    transaction_type: str = Field(max_length=50)  # RECEIPT, SALE, ADJUSTMENT, TRANSFER
    quantity_change: float  # Can be positive or negative
    reference_id: Optional[int] = None  # Links to Order, PurchaseOrder, etc.
    reference_type: Optional[str] = None  # 'order', 'purchase', 'adjustment'
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    tenant: Optional[Tenant] = Relationship()
    inventory_item: Optional[InventoryItem] = Relationship(back_populates='transactions')


class RefreshToken(SQLModel, table=True):
    token_id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key='user.user_id', index=True)
    token_hash: str = Field(unique=True, index=True)
    expires_at: datetime
    revoked: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    user: Optional[User] = Relationship(back_populates='refresh_tokens')


class Order(SQLModel, table=True):
    order_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    location_id: int = Field(foreign_key='warehouselocation.location_id', index=True)
    order_type: str = Field(max_length=50)  # 'sales' or 'purchase'
    status: str = Field(max_length=50, default='pending')  # pending, approved, completed, cancelled
    total_amount: float = Field(default=0.0, ge=0)
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    tenant: Optional[Tenant] = Relationship(back_populates='orders')
    location: Optional[WarehouseLocation] = Relationship(back_populates='orders')
    order_lines: list['OrderLine'] = Relationship(back_populates='order')
    audit_logs: list['AuditLog'] = Relationship(back_populates='order')


class OrderLine(SQLModel, table=True):
    order_line_id: Optional[int] = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key='order.order_id', index=True)
    product_id: int = Field(foreign_key='product.product_id', index=True)
    quantity: float = Field(gt=0)
    unit_price: float = Field(gt=0)
    line_total: float = Field(gt=0)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    order: Optional[Order] = Relationship(back_populates='order_lines')
    product: Optional[Product] = Relationship(back_populates='order_lines')


class AuditLog(SQLModel, table=True):
    audit_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    user_id: Optional[int] = Field(default=None, foreign_key='user.user_id')
    action: str = Field(max_length=100)  # 'CREATE', 'UPDATE', 'DELETE'
    entity_type: str = Field(max_length=100)  # 'Order', 'InventoryItem'
    entity_id: int
    changes: Optional[dict] = Field(sa_column=Column(JSON), default={})
    ip_address: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow, index=True)

    tenant: Optional[Tenant] = Relationship(back_populates='audit_logs')
    user: Optional[User] = Relationship()
    order: Optional[Order] = Relationship(back_populates='audit_logs')


class Post(SQLModel, table=True):
    post_id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key='user.user_id')
    content: str = Field(max_length=1000)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    user: Optional[User] = Relationship(back_populates='posts')
    last_received_at: Optional[datetime] = None
    days_in_inventory: Optional[int] = Field(default=0, ge=0)
    discount_percentage: float = Field(default=0.0, ge=0.0, le=100.0)

    tenant: Optional[Tenant] = Relationship()
    location: Optional[WarehouseLocation] = Relationship(back_populates='inventory_items')
    product: Optional[Product] = Relationship(back_populates='inventory_items')
    transactions: list['InventoryTransaction'] = Relationship(back_populates='inventory_item')


class InventoryTransaction(SQLModel, table=True):
    transaction_id: Optional[int] = Field(default=None, primary_key=True)
    inventory_item_id: int = Field(foreign_key='inventory_item.inventory_item_id', index=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    user_id: int = Field(foreign_key='user.user_id', index=True)
    event_type: str = Field(max_length=80)
    quantity_change: int
    previous_on_hand: int
    new_on_hand: int
    occurred_at: datetime = Field(default_factory=datetime.utcnow)
    transaction_metadata: Optional[dict] = Field(sa_column=Column(JSON), default={})

    inventory_item: Optional[InventoryItem] = Relationship(back_populates='transactions')


class Customer(SQLModel, table=True):
    customer_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    name: str = Field(max_length=200)
    email: Optional[str] = Field(default=None, max_length=254)
    phone: Optional[str] = Field(default=None, max_length=50)
    address: Optional[str] = None
    active: bool = Field(default=True)

    tenant: Optional[Tenant] = Relationship()
    orders: list['Order'] = Relationship(back_populates='customer')


class Order(SQLModel, table=True):
    order_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    location_id: int = Field(foreign_key='warehouse_location.location_id', index=True)
    customer_id: Optional[int] = Field(default=None, foreign_key='customer.customer_id', index=True)
    created_by: int = Field(foreign_key='user.user_id', index=True)
    status: str = Field(default='draft', max_length=30)
    total_amount: float = Field(default=0.0, ge=0.0)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    tenant: Optional[Tenant] = Relationship(back_populates='orders')
    location: Optional[WarehouseLocation] = Relationship(back_populates='orders')
    customer: Optional[Customer] = Relationship(back_populates='orders')
    lines: list['OrderLine'] = Relationship(back_populates='order')


class OrderLine(SQLModel, table=True):
    order_line_id: Optional[int] = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key='order.order_id', index=True)
    product_id: int = Field(foreign_key='product.product_id', index=True)
    quantity: int = Field(gt=0)
    unit_price: float = Field(gt=0)

    order: Optional[Order] = Relationship(back_populates='lines')
    product: Optional[Product] = Relationship(back_populates='order_lines')


class AuditLog(SQLModel, table=True):
    audit_log_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    user_id: int = Field(foreign_key='user.user_id', index=True)
    event_type: str = Field(max_length=80)
    object_type: str = Field(max_length=80)
    object_id: int
    changed_data: Dict = Field(sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=datetime.utcnow)

    tenant: Optional[Tenant] = Relationship(back_populates='audit_logs')


# Pydantic schemas for API
class TenantCreate(SQLModel):
    name: str = Field(min_length=1, max_length=120)


class TenantResponse(SQLModel):
    tenant_id: int
    name: str
    created_at: datetime
    active: bool


class WarehouseLocationCreate(SQLModel):
    name: str = Field(min_length=1, max_length=100)
    address: str


class WarehouseLocationResponse(SQLModel):
    location_id: int
    tenant_id: int
    name: str
    address: str
    active: bool


class UserCreate(SQLModel):
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=8)
    role: UserRole = UserRole.sales_agent


class UserResponse(SQLModel):
    user_id: int
    tenant_id: int
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime


class SupplierCreate(SQLModel):
    name: str = Field(min_length=1, max_length=200)
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    address: Optional[str] = None


class SupplierResponse(SQLModel):
    supplier_id: int
    tenant_id: int
    name: str
    contact_email: Optional[str]
    contact_phone: Optional[str]
    address: Optional[str]
    active: bool


class ProductCreate(SQLModel):
    supplier_id: Optional[int] = None
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    category: ProductCategory
    unit_price: float = Field(gt=0)
    unit_of_measure: str = Field(min_length=1, max_length=50)
    transaction_metadata: Optional[dict] = None


class ProductResponse(SQLModel):
    product_id: int
    tenant_id: int
    supplier_id: Optional[int]
    sku: str
    name: str
    category: ProductCategory
    unit_price: float
    unit_of_measure: str
    transaction_metadata: Optional[dict]
    active: bool


class InventoryItemResponse(SQLModel):
    inventory_item_id: int
    tenant_id: int
    location_id: int
    product_id: int
    on_hand_quantity: int
    reserved_quantity: int
    available_quantity: int
    last_received_at: Optional[datetime]
    days_in_inventory: Optional[int]
    discount_percentage: float


class InventoryTransactionCreate(SQLModel):
    event_type: str = Field(min_length=1, max_length=80)
    quantity_change: int
    transaction_metadata: Optional[dict] = None


class InventoryTransactionResponse(SQLModel):
    transaction_id: int
    inventory_item_id: int
    tenant_id: int
    user_id: int
    event_type: str
    quantity_change: int
    previous_on_hand: int
    new_on_hand: int
    occurred_at: datetime
    transaction_metadata: Optional[dict]


class CustomerCreate(SQLModel):
    name: str = Field(min_length=1, max_length=200)
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None


class CustomerResponse(SQLModel):
    customer_id: int
    tenant_id: int
    name: str
    email: Optional[str]
    phone: Optional[str]
    address: Optional[str]
    active: bool


class OrderCreate(SQLModel):
    location_id: int
    customer_id: Optional[int] = None
    lines: list['OrderLineCreate']


class OrderLineCreate(SQLModel):
    product_id: int
    quantity: int = Field(gt=0)
    unit_price: float = Field(gt=0)


class OrderResponse(SQLModel):
    order_id: int
    tenant_id: int
    location_id: int
    customer_id: Optional[int]
    created_by: int
    status: str
    total_amount: float
    created_at: datetime
    lines: list['OrderLineResponse']


class OrderLineResponse(SQLModel):
    order_line_id: int
    order_id: int
    product_id: int
    quantity: int
    unit_price: float


class AuditLogResponse(SQLModel):
    audit_log_id: int
    tenant_id: int
    user_id: int
    event_type: str
    object_type: str
    object_id: int
    changed_data: Dict
    created_at: datetime
class RefreshToken(SQLModel, table=True):
    refresh_token_id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.user_id")
    token_hash: str = Field(unique=True)
    expires_at: datetime
    revoked: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    user: User = Relationship(back_populates="refresh_tokens")


class Post(SQLModel, table=True):
    post_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    user_id: int = Field(foreign_key="user.user_id")
    title: str = Field(max_length=200)
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    user: User = Relationship(back_populates="posts")


# ==================== RBAC SYSTEM ====================

class Role(SQLModel, table=True):
    """User roles: OWNER, MANAGER, STAFF, AUDITOR"""
    role_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    name: str = Field(max_length=50)  # OWNER, MANAGER, STAFF, AUDITOR
    description: str = Field(default="", max_length=500)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    permissions: list['Permission'] = Relationship(back_populates='roles', link_model='RolePermission')


class Permission(SQLModel, table=True):
    """System permissions: inventory.read, orders.write, etc"""
    permission_id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True, max_length=100)
    description: str = Field(default="", max_length=500)
    
    roles: list['Role'] = Relationship(back_populates='permissions', link_model='RolePermission')


class RolePermission(SQLModel, table=True):
    """Junction table between roles and permissions"""
    role_id: int = Field(foreign_key='role.role_id', primary_key=True)
    permission_id: int = Field(foreign_key='permission.permission_id', primary_key=True)


class TenantMember(SQLModel, table=True):
    """Users in a tenant with their roles"""
    tenant_member_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    user_id: int = Field(foreign_key='user.user_id')
    role_id: int = Field(foreign_key='role.role_id')
    status: str = Field(default='active', max_length=20)  # active, inactive
    joined_at: datetime = Field(default_factory=datetime.utcnow)


# ==================== INVENTORY SYSTEM ====================

class ProductVariant(SQLModel, table=True):
    """SKU-level product variants with pricing"""
    variant_id: Optional[int] = Field(default=None, primary_key=True)
    product_id: int = Field(foreign_key='product.product_id', index=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    sku: str = Field(index=True, max_length=64)  # Unique per tenant
    barcode: Optional[str] = Field(default=None, index=True, max_length=100)
    attributes: Optional[dict] = Field(sa_column=Column(JSON), default=None)  # size, color, etc
    cost_price: float = Field(gt=0)
    selling_price: float = Field(gt=0)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class StockLevel(SQLModel, table=True):
    """Stock quantities per warehouse per variant"""
    stock_level_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    warehouse_id: int = Field(foreign_key='warehouse_location.location_id', index=True)
    variant_id: int = Field(foreign_key='product_variant.variant_id', index=True)
    quantity: int = Field(default=0, ge=0)  # Physical on hand
    reserved_quantity: int = Field(default=0, ge=0)  # Reserved for orders
    available_quantity: int = Field(default=0, ge=0)  # Computed: quantity - reserved
    reorder_level: int = Field(default=0, ge=0)
    last_updated: datetime = Field(default_factory=datetime.utcnow)


class InventoryMovement(SQLModel, table=True):
    """Ledger of all inventory changes (source of truth)"""
    movement_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    variant_id: int = Field(foreign_key='product_variant.variant_id', index=True)
    warehouse_id: int = Field(foreign_key='warehouse_location.location_id', index=True)
    type: str = Field(max_length=30)  # PURCHASE, SALE, TRANSFER_IN, TRANSFER_OUT, ADJUSTMENT
    quantity_change: int  # Can be positive or negative
    reference_type: Optional[str] = Field(default=None, max_length=50)  # PurchaseOrder, SalesOrder, Transfer
    reference_id: Optional[int] = None
    created_by: Optional[int] = Field(default=None, foreign_key='user.user_id')
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    notes: Optional[str] = None


# ==================== PURCHASE SYSTEM ====================

class PurchaseOrder(SQLModel, table=True):
    """Purchase orders from suppliers"""
    purchase_order_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    supplier_id: int = Field(foreign_key='supplier.supplier_id', index=True)
    status: str = Field(default='draft', max_length=30)  # DRAFT, APPROVED, RECEIVED, CANCELLED
    total_cost: float = Field(default=0.0, ge=0.0)
    expected_delivery: Optional[datetime] = None
    received_at: Optional[datetime] = None
    created_by: Optional[int] = Field(default=None, foreign_key='user.user_id')
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)


class PurchaseItem(SQLModel, table=True):
    """Line items in purchase orders"""
    purchase_item_id: Optional[int] = Field(default=None, primary_key=True)
    purchase_order_id: int = Field(foreign_key='purchase_order.purchase_order_id', index=True)
    variant_id: int = Field(foreign_key='product_variant.variant_id')
    quantity: int = Field(gt=0)
    unit_cost: float = Field(gt=0)
    received_quantity: int = Field(default=0, ge=0)


class SalesOrder(SQLModel, table=True):
    """Sales orders to customers"""
    sales_order_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    customer_id: Optional[int] = Field(default=None, foreign_key='customer.customer_id')
    status: str = Field(default='pending', max_length=30)  # PENDING, PAID, COMPLETED, CANCELLED
    total_price: float = Field(default=0.0, ge=0.0)
    discount_amount: Optional[float] = Field(default=None, ge=0.0)
    created_by: Optional[int] = Field(default=None, foreign_key='user.user_id')
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    completed_at: Optional[datetime] = None


class SalesItem(SQLModel, table=True):
    """Line items in sales orders"""
    sales_item_id: Optional[int] = Field(default=None, primary_key=True)
    sales_order_id: int = Field(foreign_key='sales_order.sales_order_id', index=True)
    variant_id: int = Field(foreign_key='product_variant.variant_id')
    quantity: int = Field(gt=0)
    unit_price: float = Field(gt=0)


# ==================== TRANSFERS SYSTEM ====================

class StockTransfer(SQLModel, table=True):
    """Stock transfers between warehouses"""
    transfer_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    from_warehouse_id: int = Field(foreign_key='warehouse_location.location_id', index=True)
    to_warehouse_id: int = Field(foreign_key='warehouse_location.location_id', index=True)
    status: str = Field(default='requested', max_length=30)  # REQUESTED, SHIPPED, RECEIVED, CANCELLED
    created_by: Optional[int] = Field(default=None, foreign_key='user.user_id')
    created_at: datetime = Field(default_factory=datetime.utcnow)
    received_at: Optional[datetime] = None


class TransferItem(SQLModel, table=True):
    """Line items in transfers"""
    transfer_item_id: Optional[int] = Field(default=None, primary_key=True)
    transfer_id: int = Field(foreign_key='stock_transfer.transfer_id', index=True)
    variant_id: int = Field(foreign_key='product_variant.variant_id')
    quantity: int = Field(gt=0)
    received_quantity: int = Field(default=0, ge=0)


# ==================== NOTIFICATIONS ====================

class Notification(SQLModel, table=True):
    """User notifications (low stock, alerts, etc)"""
    notification_id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key='tenant.tenant_id', index=True)
    user_id: Optional[int] = Field(default=None, foreign_key='user.user_id')
    type: str = Field(max_length=50)  # LOW_STOCK, DEAD_STOCK, ORDER_ALERT, SYSTEM
    title: str = Field(max_length=200)
    message: str
    is_read: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)
