"""
Debug version of Asset Mapping API endpoints.
"""

import asyncio
import logging
from typing import List, Optional, Dict, Any
from uuid import UUID, uuid4
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.detected_asset import DetectedAsset, AssetType
from app.models.administrative import Village
from app.services.asset_mapping_service import AssetMappingService
from app.core.redis_client import redis_client

logger = logging.getLogger(__name__)
router = APIRouter()

print("1. Basic setup complete")

# Test Pydantic models
class CoordinateModel(BaseModel):
    """Coordinate model for bounding box."""
    min_longitude: float = Field(..., ge=-180, le=180, description="Minimum longitude")
    min_latitude: float = Field(..., ge=-90, le=90, description="Minimum latitude")
    max_longitude: float = Field(..., ge=-180, le=180, description="Maximum longitude")
    max_latitude: float = Field(..., ge=-90, le=90, description="Maximum latitude")
    
    def to_tuple(self) -> tuple:
        """Convert to tuple format (min_lon, min_lat, max_lon, max_lat)."""
        return (self.min_longitude, self.min_latitude, self.max_longitude, self.max_latitude)

print("2. CoordinateModel defined")

class ProcessingMetadata(BaseModel):
    """Processing metadata model."""
    processing_time_seconds: float
    num_tiles_processed: int
    satellite_source: str
    coordinates: List[float]
    model_versions: Dict[str, str]
    processing_timestamp: str
    tile_size: int

print("3. ProcessingMetadata defined")

# Test async function
async def test_async_function():
    """Test async function."""
    return "async works"

print("4. Async function defined")

# Test simple endpoint
@router.get("/test")
async def test_endpoint():
    """Test endpoint."""
    return {"message": "test"}

print(f"5. Router has {len(router.routes)} routes")

# Test more complex endpoint
@router.get("/village/{village_id}")
async def get_village_assets_simple(
    village_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Simple village assets endpoint."""
    return {"village_id": village_id, "message": "simple endpoint works"}

print(f"6. Router has {len(router.routes)} routes")

print("Debug complete - all basic components work")