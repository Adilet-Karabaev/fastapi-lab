"""
Comprehensive test suite for LeanStock inventory management system.
Tests cover authentication, inventory operations, orders, and audit logging.

Run with: pytest test_leanstock.py -v
"""
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine
from sqlmodel import SQLModel
from sqlalchemy.pool import StaticPool
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main import app
from database import get_session
from models import (
    Tenant, User, UserRole, WarehouseLocation, Product, ProductCategory,
    InventoryItem, Order, OrderLine, OrderStatus, AuditLog, Supplier
)
from auth_utils import get_password_hash
from jwt_utils import create_access_token


# Test database setup
@pytest.fixture(name="session")
def session_fixture():
    """Create in-memory test database"""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session: Session):
    """Create test client with test database"""
    def get_session_override():
        return session
    
    app.dependency_overrides[get_session] = get_session_override
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


# Setup fixtures
@pytest.fixture
def test_tenant(session: Session):
    """Create a test tenant"""
    tenant = Tenant(name="Test Company")
    session.add(tenant)
    session.commit()
    session.refresh(tenant)
    return tenant


@pytest.fixture
def test_user(session: Session, test_tenant: Tenant):
    """Create a test user"""
    user = User(
        tenant_id=test_tenant.tenant_id,
        email="test@example.com",
        full_name="Test User",
        hashed_password=get_password_hash("TestPassword123!"),
        role=UserRole.admin,
        is_active=True
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@pytest.fixture
def test_location(session: Session, test_tenant: Tenant):
    """Create a test warehouse location"""
    location = WarehouseLocation(
        tenant_id=test_tenant.tenant_id,
        name="Main Warehouse",
        address="123 Main St"
    )
    session.add(location)
    session.commit()
    session.refresh(location)
    return location


@pytest.fixture
def test_product(session: Session, test_tenant: Tenant):
    """Create a test product"""
    product = Product(
        tenant_id=test_tenant.tenant_id,
        sku="TEST-001",
        name="Test Product",
        category=ProductCategory.finished_goods,
        unit_price=100.0,
        unit_of_measure="units"
    )
    session.add(product)
    session.commit()
    session.refresh(product)
    return product


@pytest.fixture
def auth_headers(test_user: User):
    """Generate auth headers with valid JWT token"""
    access_token = create_access_token({
        "sub": str(test_user.user_id),
        "email": test_user.email,
        "role": test_user.role.value,
        "tenant_id": str(test_user.tenant_id),
    })
    return {"Authorization": f"Bearer {access_token}"}


# ===================== AUTHENTICATION TESTS =====================

class TestAuthentication:
    def test_register_success(self, client: TestClient):
        """Test successful user registration"""
        response = client.post("/api/auth/register", json={
            "email": "newuser@example.com",
            "password": "SecurePass123!",
            "full_name": "New User",
            "company_name": "New Company"
        })
        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
    
    def test_register_weak_password(self, client: TestClient):
        """Test registration fails with weak password"""
        response = client.post("/api/auth/register", json={
            "email": "newuser@example.com",
            "password": "weakpass",
            "full_name": "New User"
        })
        assert response.status_code == 400
    
    def test_register_duplicate_email(self, client: TestClient, test_user: User):
        """Test registration fails with duplicate email"""
        response = client.post("/api/auth/register", json={
            "email": test_user.email,
            "password": "SecurePass123!",
            "full_name": "Another User"
        })
        assert response.status_code == 400
    
    def test_login_success(self, client: TestClient, test_user: User):
        """Test successful login"""
        response = client.post("/api/auth/login", json={
            "email": test_user.email,
            "password": "TestPassword123!"
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
    
    def test_login_invalid_credentials(self, client: TestClient, test_user: User):
        """Test login fails with invalid credentials"""
        response = client.post("/api/auth/login", json={
            "email": test_user.email,
            "password": "WrongPassword123"
        })
        assert response.status_code == 401
    
    def test_get_current_user(self, client: TestClient, auth_headers: dict):
        """Test retrieving current user info"""
        response = client.get("/api/auth/me", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "test@example.com"
        assert data["role"] == "admin"

    def test_email_verification_blocks_login_until_verified(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ):
        """When verification is required, newly registered users cannot log in until token verification."""
        import routers.auth as auth_router

        monkeypatch.setattr(auth_router.settings, "EMAIL_VERIFICATION_REQUIRED", True)
        monkeypatch.setattr(auth_router, "generate_url_token", lambda: "fixed-verification-token")

        queued_emails = []
        monkeypatch.setattr(auth_router, "enqueue_email", lambda **job: queued_emails.append(job))

        register_response = client.post("/api/auth/register", json={
            "email": "verify-required@example.com",
            "password": "SecurePass123!",
            "full_name": "Verify Required",
            "company_name": "Verification Co",
        })
        assert register_response.status_code == 201
        assert queued_emails
        assert queued_emails[0]["event_type"] == "auth.email_verification"

        login_before_verify = client.post("/api/auth/login", json={
            "email": "verify-required@example.com",
            "password": "SecurePass123!",
        })
        assert login_before_verify.status_code == 403

        verify_response = client.post("/api/auth/verify-email", json={
            "token": "fixed-verification-token"
        })
        assert verify_response.status_code == 200

        login_after_verify = client.post("/api/auth/login", json={
            "email": "verify-required@example.com",
            "password": "SecurePass123!",
        })
        assert login_after_verify.status_code == 200

    def test_password_reset_enqueues_email_job(
        self, client: TestClient, test_user: User, monkeypatch: pytest.MonkeyPatch
    ):
        """Password reset endpoint must enqueue an email job without exposing account existence."""
        import routers.auth as auth_router

        queued_emails = []
        monkeypatch.setattr(auth_router, "generate_url_token", lambda: "fixed-reset-token")
        monkeypatch.setattr(auth_router, "enqueue_email", lambda **job: queued_emails.append(job))

        response = client.post("/api/auth/password-reset/request", json={"email": test_user.email})
        assert response.status_code == 200
        assert queued_emails
        assert queued_emails[0]["event_type"] == "auth.password_reset"

    def test_refresh_rotates_refresh_token(self, client: TestClient, test_user: User):
        """Refresh endpoint must revoke the old refresh token and issue a new one."""
        login_response = client.post("/api/auth/login", json={
            "email": test_user.email,
            "password": "TestPassword123!",
        })
        assert login_response.status_code == 200
        old_refresh = login_response.json()["refresh_token"]

        refresh_response = client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
        assert refresh_response.status_code == 200
        new_refresh = refresh_response.json()["refresh_token"]
        assert new_refresh != old_refresh

        replay_response = client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
        assert replay_response.status_code == 401

        confirm = client.post("/api/auth/password-reset/confirm", json={
            "token": "fixed-reset-token",
            "new_password": "NewSecurePass123!",
        })
        assert confirm.status_code == 200


# ===================== INVENTORY TESTS =====================

class TestInventory:
    def test_adjust_stock_success(
        self, client: TestClient, session: Session, test_tenant: Tenant,
        test_location: WarehouseLocation, test_product: Product,
        test_user: User, auth_headers: dict
    ):
        """Test successful inventory adjustment"""
        # Create inventory item
        item = InventoryItem(
            tenant_id=test_tenant.tenant_id,
            location_id=test_location.location_id,
            product_id=test_product.product_id,
            on_hand_quantity=100.0
        )
        session.add(item)
        session.commit()
        session.refresh(item)
        
        # Adjust stock
        response = client.post("/api/inventory/adjust", 
            json={
                "inventory_item_id": item.inventory_item_id,
                "quantity_change": -10.0,
                "reason": "Sales"
            },
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["on_hand_quantity"] == 90.0
    
    def test_adjust_stock_negative_balance(
        self, client: TestClient, session: Session, test_tenant: Tenant,
        test_location: WarehouseLocation, test_product: Product,
        auth_headers: dict
    ):
        """Test adjustment fails when balance would go negative"""
        item = InventoryItem(
            tenant_id=test_tenant.tenant_id,
            location_id=test_location.location_id,
            product_id=test_product.product_id,
            on_hand_quantity=5.0
        )
        session.add(item)
        session.commit()
        session.refresh(item)
        
        response = client.post("/api/inventory/adjust",
            json={
                "inventory_item_id": item.inventory_item_id,
                "quantity_change": -10.0,
                "reason": "Invalid"
            },
            headers=auth_headers
        )
        assert response.status_code == 409  # Conflict
    
    def test_transfer_stock_success(
        self, client: TestClient, session: Session, test_tenant: Tenant,
        test_location: WarehouseLocation, test_product: Product,
        auth_headers: dict
    ):
        """Test successful stock transfer between locations"""
        # Create source inventory
        source = InventoryItem(
            tenant_id=test_tenant.tenant_id,
            location_id=test_location.location_id,
            product_id=test_product.product_id,
            on_hand_quantity=100.0
        )
        session.add(source)
        session.commit()
        session.refresh(source)
        
        # Create destination location
        dest_location = WarehouseLocation(
            tenant_id=test_tenant.tenant_id,
            name="Secondary Warehouse",
            address="456 Secondary St"
        )
        session.add(dest_location)
        session.commit()
        session.refresh(dest_location)
        
        # Transfer stock
        response = client.post("/api/inventory/transfer",
            json={
                "source_inventory_id": source.inventory_item_id,
                "destination_location_id": dest_location.location_id,
                "product_id": test_product.product_id,
                "quantity": 25.0,
                "reason": "Rebalancing"
            },
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["quantity_transferred"] == 25.0
        assert data["source_new_quantity"] == 75.0

    def test_transfer_stock_insufficient_balance(
        self, client: TestClient, session: Session, test_tenant: Tenant,
        test_location: WarehouseLocation, test_product: Product,
        auth_headers: dict
    ):
        """Transfer must fail with 409 when source balance is insufficient."""
        source = InventoryItem(
            tenant_id=test_tenant.tenant_id,
            location_id=test_location.location_id,
            product_id=test_product.product_id,
            on_hand_quantity=5.0,
            reserved_quantity=0.0,
        )
        session.add(source)
        session.commit()
        session.refresh(source)

        dest_location = WarehouseLocation(
            tenant_id=test_tenant.tenant_id,
            name="Overflow Warehouse",
            address="789 Overflow St"
        )
        session.add(dest_location)
        session.commit()
        session.refresh(dest_location)

        response = client.post(
            "/api/inventory/transfer",
            json={
                "source_inventory_id": source.inventory_item_id,
                "destination_location_id": dest_location.location_id,
                "product_id": test_product.product_id,
                "quantity": 10.0,
                "reason": "Over-transfer check"
            },
            headers=auth_headers,
        )
        assert response.status_code == 409


# ===================== ORDER TESTS =====================

class TestOrders:
    def test_create_order_success(
        self, client: TestClient, test_tenant: Tenant,
        test_location: WarehouseLocation, test_product: Product,
        auth_headers: dict
    ):
        """Test successful order creation"""
        response = client.post("/api/orders",
            json={
                "tenant_id": test_tenant.tenant_id,
                "location_id": test_location.location_id,
                "order_type": "sales",
                "lines": [{
                    "product_id": test_product.product_id,
                    "quantity": 10.0,
                    "unit_price": 100.0
                }],
                "notes": "Test order"
            },
            headers=auth_headers
        )
        assert response.status_code == 201
        data = response.json()
        assert data["status"] == "draft"
        assert data["total_amount"] == 1000.0
    
    def test_reserve_order_success(
        self, client: TestClient, session: Session, test_tenant: Tenant,
        test_location: WarehouseLocation, test_product: Product,
        auth_headers: dict
    ):
        """Test successful order stock reservation"""
        # Create inventory
        item = InventoryItem(
            tenant_id=test_tenant.tenant_id,
            location_id=test_location.location_id,
            product_id=test_product.product_id,
            on_hand_quantity=100.0
        )
        session.add(item)
        session.commit()
        session.refresh(item)
        
        # Create order
        order = Order(
            tenant_id=test_tenant.tenant_id,
            location_id=test_location.location_id,
            order_type="sales",
            status=OrderStatus.draft,
            total_amount=1000.0
        )
        session.add(order)
        session.flush()
        
        line = OrderLine(
            order_id=order.order_id,
            product_id=test_product.product_id,
            quantity=10.0,
            unit_price=100.0,
            line_total=1000.0
        )
        session.add(line)
        session.commit()
        session.refresh(order)
        
        # Reserve
        response = client.post(f"/api/orders/{order.order_id}/reserve",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "reserved"
        assert data["reservation_ttl_seconds"] == 900
        assert data["reserved_expires_at"]


class TestSupplierWorkflow:
    def test_purchase_order_enqueues_supplier_confirmation_email(
        self, client: TestClient, session: Session, test_tenant: Tenant,
        test_location: WarehouseLocation, test_product: Product,
        auth_headers: dict, monkeypatch: pytest.MonkeyPatch
    ):
        """Purchase order workflow must queue a supplier confirmation business email."""
        import routers.suppliers as suppliers_router

        queued_emails = []
        monkeypatch.setattr(suppliers_router, "enqueue_email", lambda **job: queued_emails.append(job))

        supplier = Supplier(
            tenant_id=test_tenant.tenant_id,
            name="Email Supplier",
            contact_email="supplier@example.com",
        )
        session.add(supplier)
        session.commit()
        session.refresh(supplier)

        response = client.post(
            f"/api/suppliers/{supplier.supplier_id}/purchase-orders",
            json={
                "tenant_id": test_tenant.tenant_id,
                "location_id": test_location.location_id,
                "lines": [{
                    "product_id": test_product.product_id,
                    "quantity": 3,
                    "unit_price": 80,
                }],
                "notes": "Test purchase order",
            },
            headers=auth_headers,
        )
        assert response.status_code == 201
        assert queued_emails
        assert queued_emails[0]["event_type"] == "purchase_order.confirmation"


# ===================== AUDIT TESTS =====================

class TestAudit:
    def test_audit_log_created_on_inventory_change(
        self, client: TestClient, session: Session, test_tenant: Tenant,
        test_location: WarehouseLocation, test_product: Product,
        auth_headers: dict
    ):
        """Test that audit logs are created for inventory changes"""
        # Create inventory
        item = InventoryItem(
            tenant_id=test_tenant.tenant_id,
            location_id=test_location.location_id,
            product_id=test_product.product_id,
            on_hand_quantity=100.0
        )
        session.add(item)
        session.commit()
        session.refresh(item)
        
        # Make adjustment
        client.post("/api/inventory/adjust",
            json={
                "inventory_item_id": item.inventory_item_id,
                "quantity_change": -10.0,
                "reason": "Test"
            },
            headers=auth_headers
        )
        
        # Verify audit log
        response = client.get("/api/audit/logs", headers=auth_headers)
        assert response.status_code == 200
        logs = response.json()
        assert len(logs) > 0
        assert logs[0]["entity_type"] == "InventoryItem"
        assert logs[0]["action"] == "UPDATE"


# ===================== RBAC TESTS =====================

class TestRBAC:
    def test_unauthorized_user_cannot_create_product(
        self, client: TestClient, session: Session, test_tenant: Tenant, 
        auth_headers: dict
    ):
        """Test that unauthorized users cannot create products"""
        # Create a sales agent user
        user = User(
            tenant_id=test_tenant.tenant_id,
            email="agent@example.com",
            hashed_password=get_password_hash("Password123!"),
            role=UserRole.sales_agent
        )
        session.add(user)
        session.commit()
        
        agent_token = create_access_token({
            "sub": str(user.user_id),
            "email": user.email,
            "role": user.role.value,
            "tenant_id": str(user.tenant_id),
        })
        agent_headers = {"Authorization": f"Bearer {agent_token}"}
        
        # Try to create product (should fail)
        response = client.post("/api/products",
            json={
                "tenant_id": test_tenant.tenant_id,
                "sku": "TEST-002",
                "name": "Unauthorized Product",
                "category": "finished_goods",
                "unit_price": 100.0,
                "unit_of_measure": "units"
            },
            headers=agent_headers
        )
        assert response.status_code == 403

    def test_sales_agent_cannot_transfer_stock(
        self, client: TestClient, session: Session, test_tenant: Tenant,
        test_location: WarehouseLocation, test_product: Product
    ):
        """Role guard must return 403 for sales_agent on transfer endpoint."""
        source = InventoryItem(
            tenant_id=test_tenant.tenant_id,
            location_id=test_location.location_id,
            product_id=test_product.product_id,
            on_hand_quantity=50.0
        )
        session.add(source)

        dest_location = WarehouseLocation(
            tenant_id=test_tenant.tenant_id,
            name="Transfer Deny Warehouse",
            address="No Access Ave"
        )
        session.add(dest_location)

        user = User(
            tenant_id=test_tenant.tenant_id,
            email="sales-blocked@example.com",
            hashed_password=get_password_hash("Password123!"),
            role=UserRole.sales_agent
        )
        session.add(user)
        session.commit()
        session.refresh(source)
        session.refresh(dest_location)
        session.refresh(user)

        token = create_access_token({
            "sub": str(user.user_id),
            "email": user.email,
            "role": user.role.value,
            "tenant_id": str(user.tenant_id),
        })
        headers = {"Authorization": f"Bearer {token}"}

        response = client.post(
            "/api/inventory/transfer",
            json={
                "source_inventory_id": source.inventory_item_id,
                "destination_location_id": dest_location.location_id,
                "product_id": test_product.product_id,
                "quantity": 5.0,
                "reason": "Should be forbidden"
            },
            headers=headers,
        )
        assert response.status_code == 403


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
