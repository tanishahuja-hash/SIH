#!/usr/bin/env python3

import sys
import traceback

try:
    print("Testing imports...")
    
    print("1. Testing FastAPI import...")
    from fastapi import APIRouter
    print("   ✓ FastAPI import OK")
    
    print("2. Testing basic router creation...")
    test_router = APIRouter()
    print("   ✓ Router creation OK")
    
    print("3. Testing asset mapping module import...")
    import app.api.v1.endpoints.asset_mapping as am
    print("   ✓ Module import OK")
    
    print("4. Checking module attributes...")
    attrs = [attr for attr in dir(am) if not attr.startswith('_')]
    print(f"   Available attributes: {attrs}")
    
    print("5. Checking if router exists...")
    if hasattr(am, 'router'):
        print(f"   ✓ Router found with {len(am.router.routes)} routes")
    else:
        print("   ✗ Router not found")
        
        # Try to find where the error occurs
        print("6. Trying to execute the module step by step...")
        
        # Read the file and try to execute it line by line
        with open('app/api/v1/endpoints/asset_mapping.py', 'r') as f:
            content = f.read()
            
        # Try to compile the module
        try:
            compile(content, 'app/api/v1/endpoints/asset_mapping.py', 'exec')
            print("   ✓ Module compiles OK")
        except Exception as e:
            print(f"   ✗ Compilation error: {e}")
            
except Exception as e:
    print(f"Error: {e}")
    traceback.print_exc()