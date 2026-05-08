"""Product catalog management endpoints"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlmodel import Session, select
from auth_utils import get_current_user, require_role
from database import get_session
from models import Product, ProductCategory, User, UserRole, Supplier, AuditLog
from pydantic import BaseModel, Field
from typing import Optional, List

router = APIRouter(prefix="/products", tags=["products"])


class ProductCreate(BaseModel):
    tenant_id: int = Field(..., description="Tenant ID")
    sku: str = Field(..., min_length=1, max_length=64, description="Stock keeping unit")
    name: str = Field(..., min_length=1, max_length=200)
    category: ProductCategory
    unit_price: float = Field(..., gt=0)
    unit_of_measure: str = Field(..., min_length=1, max_length=50)
    supplier_id: Optional[int] = None


class ProductResponse(BaseModel):
    product_id: int
    tenant_id: int
    sku: str
    name: str
    category: str
    unit_price: float
    unit_of_measure: str
    active: bool
    created_at: str


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[ProductCategory] = None
    unit_price: Optional[float] = Field(None, gt=0)
    unit_of_measure: Optional[str] = None
    active: Optional[bool] = None


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreate,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.warehouse_operator)),
    session: Session = Depends(get_session),
):
    """Create a new product in the catalog"""
    # Verify tenant access
    if current_user.role == UserRole.warehouse_operator and current_user.tenant_id != payload.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    # Check SKU uniqueness within tenant
    existing = session.exec(
        select(Product).where(
            Product.tenant_id == payload.tenant_id,
            Product.sku == payload.sku
        )
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SKU already exists for this tenant"
        )
    
    product = Product(
        tenant_id=payload.tenant_id,
        sku=payload.sku,
        name=payload.name,
        category=payload.category,
        unit_price=payload.unit_price,
        unit_of_measure=payload.unit_of_measure,
        supplier_id=payload.supplier_id,
        active=True
    )
    session.add(product)
    session.commit()
    session.refresh(product)
    
    # Audit log
    audit = AuditLog(
        tenant_id=payload.tenant_id,
        user_id=current_user.user_id,
        action="CREATE",
        entity_type="Product",
        entity_id=product.product_id,
        changes={
            "sku": payload.sku,
            "name": payload.name,
            "category": payload.category.value,
            "unit_price": payload.unit_price
        }
    )
    session.add(audit)
    session.commit()
    
    return ProductResponse(
        product_id=product.product_id,
        tenant_id=product.tenant_id,
        sku=product.sku,
        name=product.name,
        category=product.category.value,
        unit_price=product.unit_price,
        unit_of_measure=product.unit_of_measure,
        active=product.active,
        created_at=product.created_at.isoformat()
    )


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Get product details"""
    product = session.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    # Verify tenant access
    if current_user.tenant_id != product.tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    return ProductResponse(
        product_id=product.product_id,
        tenant_id=product.tenant_id,
        sku=product.sku,
        name=product.name,
        category=product.category.value,
        unit_price=product.unit_price,
        unit_of_measure=product.unit_of_measure,
        active=product.active,
        created_at=product.created_at.isoformat()
    )


@router.get("/tenant/{tenant_id}", response_model=List[ProductResponse])
async def list_products(
    tenant_id: int,
    current_user: User = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    session: Session = Depends(get_session),
):
    """List products for a tenant (with pagination)"""
    # Verify tenant access
    if current_user.tenant_id != tenant_id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    products = session.exec(
        select(Product)
        .where(Product.tenant_id == tenant_id, Product.active == True)
        .offset(skip)
        .limit(limit)
    ).all()
    
    return [
        ProductResponse(
            product_id=p.product_id,
            tenant_id=p.tenant_id,
            sku=p.sku,
            name=p.name,
            category=p.category.value,
            unit_price=p.unit_price,
            unit_of_measure=p.unit_of_measure,
            active=p.active,
            created_at=p.created_at.isoformat()
        )
        for p in products
    ]


@router.patch("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: int,
    payload: ProductUpdate,
    current_user: User = Depends(require_role(UserRole.admin, UserRole.warehouse_operator)),
    session: Session = Depends(get_session),
):
    """Update product"""
    product = session.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    # Verify tenant access
    if current_user.role == UserRole.warehouse_operator and current_user.tenant_id != product.tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    
    old_data = {
        "name": product.name,
        "category": product.category.value,
        "unit_price": product.unit_price,
        "unit_of_measure": product.unit_of_measure,
        "active": product.active
    }
    changes = {}
    
    if payload.name:
        product.name = payload.name
        changes["name"] = (old_data["name"], payload.name)
    if payload.category:
        product.category = payload.category
        changes["category"] = (old_data["category"], payload.category.value)
    if payload.unit_price:
        product.unit_price = payload.unit_price
        changes["unit_price"] = (old_data["unit_price"], payload.unit_price)
    if payload.unit_of_measure:
        product.unit_of_measure = payload.unit_of_measure
        changes["unit_of_measure"] = (old_data["unit_of_measure"], payload.unit_of_measure)
    if payload.active is not None:
        product.active = payload.active
        changes["active"] = (old_data["active"], payload.active)
    
    session.add(product)
    session.commit()
    session.refresh(product)
    
    # Audit log
    if changes:
        audit = AuditLog(
            tenant_id=product.tenant_id,
            user_id=current_user.user_id,
            action="UPDATE",
            entity_type="Product",
            entity_id=product.product_id,
            changes=changes
        )
        session.add(audit)
        session.commit()
    
    return ProductResponse(
        product_id=product.product_id,
        tenant_id=product.tenant_id,
        sku=product.sku,
        name=product.name,
        category=product.category.value,
        unit_price=product.unit_price,
        unit_of_measure=product.unit_of_measure,
        active=product.active,
        created_at=product.created_at.isoformat()
    )


@router.post('/', response_model=ProductResponse)
def create_product(
    product: ProductCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    if current_user.role not in [UserRole.admin, UserRole.tenant_manager, UserRole.warehouse_operator]:
        raise HTTPException(status_code=403, detail='Access denied')
    
    tenant_id = current_user.tenant_id
    db_product = Product(
        tenant_id=tenant_id,
        supplier_id=product.supplier_id,
        sku=product.sku,
        name=product.name,
        category=product.category,
        unit_price=product.unit_price,
        unit_of_measure=product.unit_of_measure,
        metadata=product.metadata
    )
    session.add(db_product)
    session.commit()
    session.refresh(db_product)
    return db_product


@router.get('/', response_model=List[ProductResponse])
def get_products(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    query = select(Product).where(Product.tenant_id == current_user.tenant_id)
    products = session.exec(query).all()
    return products


@router.get('/{product_id}', response_model=ProductResponse)
def get_product(
    product_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    product = session.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail='Product not found')
    
    if current_user.tenant_id != product.tenant_id:
        raise HTTPException(status_code=403, detail='Access denied')
    
    return product


@router.put('/{product_id}', response_model=ProductResponse)
def update_product(
    product_id: int,
    product_update: ProductCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    product = session.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail='Product not found')
    
    if current_user.tenant_id != product.tenant_id:
        raise HTTPException(status_code=403, detail='Access denied')
    
    for field, value in product_update.dict().items():
        setattr(product, field, value)
    session.commit()
    session.refresh(product)
    return product


@router.delete('/{product_id}')
def delete_product(
    product_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    product = session.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail='Product not found')
    
    if current_user.tenant_id != product.tenant_id:
        raise HTTPException(status_code=403, detail='Access denied')
    
    session.delete(product)
    session.commit()
    return {'message': 'Product deleted'}
