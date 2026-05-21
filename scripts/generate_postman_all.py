import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from main import app


OUT = ROOT / "postman"
OUT.mkdir(exist_ok=True)

BASE = "{{base_url}}"

PATH_VARS = {
    "tenant_id": "{{tenant_id}}",
    "user_id": "{{user_id}}",
    "location_id": "{{location_id}}",
    "product_id": "{{product_id}}",
    "inventory_item_id": "{{inventory_item_id}}",
    "order_id": "{{order_id}}",
    "entity_type": "{{entity_type}}",
    "entity_id": "{{entity_id}}",
}

BODY_OVERRIDES = {
    "/api/auth/register": {
        "email": "video_{{$timestamp}}@example.com",
        "password": "{{password}}",
        "full_name": "Adik",
        "company_name": "DarkStore",
    },
    "/api/auth/login": {"email": "{{email}}", "password": "{{password}}"},
    "/api/auth/refresh": {"refresh_token": "{{refresh_token}}"},
    "/api/auth/logout": {"refresh_token": "{{refresh_token}}"},
    "/api/tenants": {"name": "Video Tenant {{$timestamp}}"},
    "/api/tenants/{tenant_id}": {"name": "Video Tenant Updated", "active": True},
    "/api/locations": {
        "tenant_id": "{{tenant_id}}",
        "name": "Video Warehouse {{$timestamp}}",
        "address": "Almaty Demo Street",
    },
    "/api/products": {
        "tenant_id": "{{tenant_id}}",
        "sku": "SKU-{{$timestamp}}",
        "name": "Video Product",
        "category": "finished_goods",
        "unit_price": 100,
        "unit_of_measure": "pcs",
    },
    "/api/products/": {
        "tenant_id": "{{tenant_id}}",
        "sku": "SKU-SLASH-{{$timestamp}}",
        "name": "Video Product Slash",
        "category": "finished_goods",
        "unit_price": 150,
        "unit_of_measure": "pcs",
    },
    "/api/inventory/adjust": {
        "inventory_item_id": "{{inventory_item_id}}",
        "quantity_change": 5,
        "reason": "Video demo adjustment",
        "notes": "Added from Postman",
    },
    "/api/inventory/transfer": {
        "source_inventory_id": "{{inventory_item_id}}",
        "destination_location_id": "{{destination_location_id}}",
        "product_id": "{{product_id}}",
        "quantity": 1,
        "reason": "Video demo transfer",
    },
    "/api/orders": {
        "tenant_id": "{{tenant_id}}",
        "location_id": "{{location_id}}",
        "order_type": "sales",
        "lines": [{"product_id": "{{product_id}}", "quantity": 1, "unit_price": 100}],
        "notes": "Video demo order",
    },
    "/api/users": {
        "tenant_id": "{{tenant_id}}",
        "email": "created_user_{{$timestamp}}@example.com",
        "full_name": "Created User",
        "password": "{{password}}",
        "role": "warehouse_operator",
    },
    "/api/users/{user_id}": {
        "full_name": "Updated User",
        "role": "warehouse_operator",
        "is_active": True,
    },
}

SAVE_TESTS = {
    ("POST", "/api/auth/register"): [
        "const j = pm.response.json();",
        "if (j.access_token) pm.environment.set('access_token', j.access_token);",
        "if (j.refresh_token) pm.environment.set('refresh_token', j.refresh_token);",
    ],
    ("POST", "/api/auth/login"): [
        "const j = pm.response.json();",
        "if (j.access_token) pm.environment.set('access_token', j.access_token);",
        "if (j.refresh_token) pm.environment.set('refresh_token', j.refresh_token);",
    ],
    ("POST", "/api/auth/refresh"): [
        "const j = pm.response.json();",
        "if (j.access_token) pm.environment.set('access_token', j.access_token);",
    ],
    ("POST", "/api/tenants"): [
        "const j = pm.response.json();",
        "if (j.tenant_id) pm.environment.set('demo_tenant_id', j.tenant_id);",
    ],
    ("POST", "/api/locations"): [
        "const j = pm.response.json();",
        "if (j.location_id) pm.environment.set('created_location_id', j.location_id);",
    ],
    ("POST", "/api/products"): [
        "const j = pm.response.json();",
        "if (j.product_id) pm.environment.set('created_product_id', j.product_id);",
    ],
    ("POST", "/api/users"): [
        "const j = pm.response.json();",
        "if (j.user_id) pm.environment.set('created_user_id', j.user_id);",
    ],
    ("POST", "/api/orders"): [
        "const j = pm.response.json();",
        "if (j.order_id) pm.environment.set('order_id', j.order_id);",
    ],
}

NOAUTH = {"/", "/api/status", "/api/auth/register", "/api/auth/login", "/api/auth/refresh"}


def postman_url(raw_path: str) -> dict:
    path = raw_path
    path = path.replace("/api/tenants/{tenant_id}", "/api/tenants/{{demo_tenant_id}}")
    path = path.replace("/api/users/{user_id}", "/api/users/{{created_user_id}}")
    path = path.replace("/api/locations/{location_id}", "/api/locations/{{created_location_id}}")
    path = path.replace("/api/products/{product_id}", "/api/products/{{created_product_id}}")
    for key, value in PATH_VARS.items():
        path = path.replace("{" + key + "}", value)
    return {
        "raw": BASE + path,
        "host": [BASE],
        "path": path.lstrip("/").split("/") if path != "/" else [""],
    }


def make_item(method: str, raw_path: str, operation: dict) -> dict:
    item = {
        "name": f"{method} {raw_path}",
        "request": {
            "method": method,
            "header": [],
            "url": postman_url(raw_path),
            "description": operation.get("summary", ""),
        },
        "response": [],
    }
    if raw_path in NOAUTH:
        item["request"]["auth"] = {"type": "noauth"}
    body = BODY_OVERRIDES.get(raw_path)
    if method in {"POST", "PUT", "PATCH"} and body is not None:
        item["request"]["header"].append(
            {"key": "Content-Type", "value": "application/json", "type": "text"}
        )
        item["request"]["body"] = {
            "mode": "raw",
            "raw": json.dumps(body, indent=2),
            "options": {"raw": {"language": "json"}},
        }
    tests = SAVE_TESTS.get((method, raw_path))
    if tests:
        item["event"] = [{"listen": "test", "script": {"type": "text/javascript", "exec": tests}}]
    return item


def main() -> None:
    schema = app.openapi()
    folders: dict[str, list[dict]] = {}
    for raw_path, methods in schema["paths"].items():
        if raw_path in {"/", "/api/status"}:
            group = "00 Health"
        elif raw_path.startswith("/api/"):
            group = raw_path.split("/")[2].capitalize()
        else:
            group = "Other"
        folders.setdefault(group, [])
        for method_name, operation in methods.items():
            method = method_name.upper()
            if method in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                folders[group].append(make_item(method, raw_path, operation))

    collection = {
        "info": {
            "name": "FastAPI Lab - ALL Endpoints",
            "description": "All FastAPI endpoints from app.openapi(). Run Login first to set tokens.",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "auth": {
            "type": "bearer",
            "bearer": [{"key": "token", "value": "{{access_token}}", "type": "string"}],
        },
        "item": [{"name": name, "item": items} for name, items in sorted(folders.items())],
    }

    environment = {
        "name": "FastAPI Lab ALL Local",
        "values": [
            {"key": "base_url", "value": "http://127.0.0.1:8000", "type": "default", "enabled": True},
            {"key": "email", "value": "user@example.com", "type": "default", "enabled": True},
            {"key": "password", "value": "StrongPassword123", "type": "secret", "enabled": True},
            {"key": "access_token", "value": "", "type": "secret", "enabled": True},
            {"key": "refresh_token", "value": "", "type": "secret", "enabled": True},
            {"key": "tenant_id", "value": "1", "type": "default", "enabled": True},
            {"key": "demo_tenant_id", "value": "1", "type": "default", "enabled": True},
            {"key": "user_id", "value": "1", "type": "default", "enabled": True},
            {"key": "created_user_id", "value": "1", "type": "default", "enabled": True},
            {"key": "location_id", "value": "1", "type": "default", "enabled": True},
            {"key": "created_location_id", "value": "1", "type": "default", "enabled": True},
            {"key": "destination_location_id", "value": "2", "type": "default", "enabled": True},
            {"key": "product_id", "value": "1", "type": "default", "enabled": True},
            {"key": "created_product_id", "value": "1", "type": "default", "enabled": True},
            {"key": "inventory_item_id", "value": "1", "type": "default", "enabled": True},
            {"key": "order_id", "value": "1", "type": "default", "enabled": True},
            {"key": "entity_type", "value": "InventoryItem", "type": "default", "enabled": True},
            {"key": "entity_id", "value": "1", "type": "default", "enabled": True},
        ],
        "_postman_variable_scope": "environment",
        "_postman_exported_using": "Codex",
    }

    collection_path = OUT / "FastAPI_Lab_ALL.postman_collection.json"
    environment_path = OUT / "FastAPI_Lab_ALL.postman_environment.json"
    collection_path.write_text(json.dumps(collection, indent=2), encoding="utf-8")
    environment_path.write_text(json.dumps(environment, indent=2), encoding="utf-8")
    print(collection_path)
    print(environment_path)
    print("requests", sum(len(folder["item"]) for folder in collection["item"]))


if __name__ == "__main__":
    main()
