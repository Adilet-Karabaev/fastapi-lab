#!/usr/bin/env python
"""Debug startup script to find encoding issues"""
import sys
import traceback

print(f"Python version: {sys.version}")
print(f"Default encoding: {sys.getdefaultencoding()}")
print(f"File system encoding: {sys.getfilesystemencoding()}")

try:
    print("\n[1/5] Importing config...")
    from config import settings
    print("✅ Config imported")
    
    print("\n[2/5] Importing database...")
    from database import create_db_and_tables, get_session
    print("✅ Database imported")
    
    print("\n[3/5] Importing routers...")
    from routers import users, auth, uploads, oauth
    print("✅ Routers imported")
    
    print("\n[4/5] Importing vulnerable router...")
    from routers.vulnerable import router as vulnerable_router
    print("✅ Vulnerable router imported")
    
    print("\n[5/5] Importing main app...")
    from main import app
    print("✅ Main app created")
    
    print("\n✅ ALL IMPORTS SUCCESSFUL!")
    print("\nYou can now run:")
    print("py -m uvicorn main:app --reload")
    
except Exception as e:
    print(f"\n❌ ERROR: {type(e).__name__}")
    print(f"Message: {e}")
    print("\nFull traceback:")
    traceback.print_exc()
    sys.exit(1)
