#!/usr/bin/env python3

# Test minimal asset mapping module
import sys
import traceback

try:
    print("Testing minimal asset mapping...")
    
    # Test imports one by one
    imports_to_test = [
        "import asyncio",
        "import logging", 
        "from typing import List, Optional, Dict, Any",
        "from uuid import UUID, uuid4",
        "from datetime import datetime",
        "from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks",
        "from fastapi.responses import JSONResponse",
        "from sqlalchemy.orm import Session",
        "from pydantic import BaseModel, Field",
        "from app.core.database import get_db",
        "from app.core.security import get_current_user",
        "from app.models.user import User",
        "from app.models.detected_asset import DetectedAsset, AssetType",
        "from app.models.administrative import Village",
        "from app.services.asset_mapping_service import AssetMappingService",
        "from app.core.redis_client import redis_client"
    ]
    
    for i, import_stmt in enumerate(imports_to_test, 1):
        try:
            exec(import_stmt)
            print(f"   ✓ {i:2d}. {import_stmt}")
        except Exception as e:
            print(f"   ✗ {i:2d}. {import_stmt} - Error: {e}")
            break
    
    print("\nTesting router creation...")
    router = APIRouter()
    print("   ✓ Router created successfully")
    
except Exception as e:
    print(f"Error: {e}")
    traceback.print_exc()