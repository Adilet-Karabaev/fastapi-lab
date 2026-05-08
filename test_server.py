#!/usr/bin/env python
"""
FastAPI Security Lab - Part 6 Testing Script
Подключайтесь к работающему серверу на http://127.0.0.1:8000
"""

import requests
import json

BASE_URL = "http://127.0.0.1:8000"

print("=" * 70)
print("🔐 FastAPI Security Lab - Part 6 Testing")
print("=" * 70)

# 1. Health Check
print("\n[1] ✅ Health Check")
resp = requests.get(f"{BASE_URL}/")
print(f"Status: {resp.status_code}")
print(f"Response: {json.dumps(resp.json(), indent=2)}")

# 2. API Status
print("\n[2] ✅ API Status")
resp = requests.get(f"{BASE_URL}/api/status")
print(f"Status: {resp.status_code}")
print(f"Response: {json.dumps(resp.json(), indent=2)}")

# 3. Check Security Headers
print("\n[3] 🛡️ Security Headers Check")
resp = requests.head(f"{BASE_URL}/api/users")
important_headers = [
    "X-Frame-Options",
    "X-Content-Type-Options", 
    "X-XSS-Protection",
    "Strict-Transport-Security",
    "Content-Security-Policy"
]
for header in important_headers:
    value = resp.headers.get(header, "NOT FOUND")
    status = "✅" if value != "NOT FOUND" else "❌"
    print(f"{status} {header}: {value[:50] if len(str(value)) > 50 else value}")

# 4. List Users
print("\n[4] 📋 List Users (no auth required for now)")
resp = requests.get(f"{BASE_URL}/api/users")
print(f"Status: {resp.status_code}")
if resp.status_code == 200:
    users = resp.json()
    print(f"Found {len(users)} users")
    if users:
        print(f"Example: {json.dumps(users[0], indent=2)}")
else:
    print(f"Error: {resp.text}")

# 5. Test SQL Injection Protection (Vulnerable Endpoint)
print("\n[5] 🚨 SQL Injection Test (Vulnerable Endpoint - for learning only)")
print("Trying: /api/vulnerable/users/search?name=' OR 1=1 --")
resp = requests.get(f"{BASE_URL}/api/vulnerable/users/search", params={"name": "' OR 1=1 --"})
print(f"Status: {resp.status_code}")
print(f"Response: {resp.json() if resp.status_code == 200 else resp.text[:100]}")

# 6. Test Secure Search
print("\n[6] 🔒 SQL Injection Protection (Secure Endpoint)")
print("Trying: /api/users/search?name=admin")
resp = requests.get(f"{BASE_URL}/api/users/search", params={"name": "admin"})  
print(f"Status: {resp.status_code}")
print(f"Response: {resp.json()}")

# 7. Check CORS
print("\n[7] 🌐 CORS Check")
resp = requests.options(
    f"{BASE_URL}/api/users",
    headers={"Origin": "http://evil.com"}
)
cors_header = resp.headers.get("Access-Control-Allow-Origin", "NOT FOUND")
print(f"Access-Control-Allow-Origin: {cors_header}")
if cors_header == "NOT FOUND":
    print("✅ CORS correctly blocked unknown origin")
else:
    print("❌ CORS allows unknown origin")

# 8. Check API Documentation
print("\n[8] 📖 API Documentation available at:")
print("✅ Swagger UI: http://127.0.0.1:8000/docs")
print("✅ ReDoc: http://127.0.0.1:8000/redoc")
print("✅ OpenAPI JSON: http://127.0.0.1:8000/openapi.json")

print("\n" + "=" * 70)
print("✅ Testing Complete!")
print("=" * 70)
print("\n📝 Next steps:")
print("  1. Visit http://127.0.0.1:8000/docs to explore endpoints")
print("  2. Try creating a user with POST /api/auth/register (if available)")
print("  3. Test authentication endpoints")
print("  4. Check security protections in SECURITY_LAB.md")
print("  5. Read TESTING_GUIDE.py for more details")
