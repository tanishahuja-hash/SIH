from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer
from pydantic import BaseModel, UUID4
from typing import List, Optional
from sqlalchemy.orm import Session
import logging

from app.core.database import get_db
from app.core.security import get_current_user, require_read
from app.models.user import User
from app.models.detected_asset import DetectedAsset
from app.models.administrative import Village

logger = logging.getLogger(__name__)
router = APIRouter()
security = HTTPBearer()


class AssetResponse(BaseModel):
    id: str
    asset_type: str
    asset_type_description: str
    village_id: str
    village_name: Optional[str]
    confidence_score: float
    confidence_percentage: float
    area_hectares: float
    area_acres: float
    detection_date: str
    image_date: Optional[str]
    satellite_source: Optional[str]
    high_confidence: bool
    created_at: str

    class Config:
        from_attributes = True


@router.get("/", response_model=List[AssetResponse])
async def get_assets(
    skip: int = 0,
    limit: int = 20,
    asset_type: Optional[str] = None,
    village_id: Optional[str] = None,
    min_confidence: Optional[float] = None,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Get list of detected assets with pagination and filtering."""
    logger.info(f"Get assets requested by user: {current_user.username}")
    
    query = db.query(DetectedAsset)
    
    # Apply filters
    if asset_type:
        query = query.filter(DetectedAsset.asset_type == asset_type)
    
    if village_id:
        query = query.filter(DetectedAsset.village_id == village_id)
    
    if min_confidence:
        query = query.filter(DetectedAsset.confidence_score >= min_confidence)
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    assets = query.offset(skip).limit(limit).all()
    
    # Convert to response format
    response_assets = []
    for asset in assets:
        asset_dict = asset.to_dict()
        response_assets.append(AssetResponse(**asset_dict))
    
    return response_assets


@router.get("/{asset_id}", response_model=AssetResponse)
async def get_asset(
    asset_id: str,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Get a specific detected asset by ID."""
    logger.info(f"Get asset {asset_id} requested by user: {current_user.username}")
    
    asset = db.query(DetectedAsset).filter(DetectedAsset.id == asset_id).first()
    
    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found"
        )
    
    asset_dict = asset.to_dict()
    return AssetResponse(**asset_dict)


@router.get("/village/{village_id}", response_model=List[AssetResponse])
async def get_assets_by_village(
    village_id: str,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Get all detected assets for a specific village."""
    logger.info(f"Get assets for village {village_id} requested by user: {current_user.username}")
    
    # Check if village exists
    village = db.query(Village).filter(Village.id == village_id).first()
    if not village:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Village not found"
        )
    
    assets = db.query(DetectedAsset).filter(DetectedAsset.village_id == village_id).all()
    
    # Convert to response format
    response_assets = []
    for asset in assets:
        asset_dict = asset.to_dict()
        response_assets.append(AssetResponse(**asset_dict))
    
    return response_assets


@router.post("/analyze")
async def analyze_village_assets(
    village_id: str,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Trigger asset analysis for a village using satellite imagery."""
    logger.info(f"Asset analysis requested for village {village_id} by user: {current_user.username}")
    
    # Check if village exists
    village = db.query(Village).filter(Village.id == village_id).first()
    if not village:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Village not found"
        )
    
    # TODO: Implement actual satellite image analysis
    # For now, return a placeholder response
    return {
        "job_id": f"analysis_{village_id}_{current_user.id}",
        "status": "PENDING",
        "message": "Asset analysis job queued for processing"
    }


@router.get("/statistics/summary")
async def get_asset_statistics(
    village_id: Optional[str] = None,
    asset_type: Optional[str] = None,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Get asset detection statistics."""
    logger.info(f"Get asset statistics requested by user: {current_user.username}")
    
    query = db.query(DetectedAsset)
    
    # Apply filters
    if village_id:
        query = query.filter(DetectedAsset.village_id == village_id)
    
    if asset_type:
        query = query.filter(DetectedAsset.asset_type == asset_type)
    
    total_assets = query.count()
    high_confidence_assets = query.filter(DetectedAsset.confidence_score >= 0.8).count()
    
    # Get assets by type
    asset_type_counts = {}
    for asset_type_enum in ["AGRICULTURE", "FOREST", "WATER_BODY", "SETTLEMENT", "INFRASTRUCTURE"]:
        count = query.filter(DetectedAsset.asset_type == asset_type_enum).count()
        asset_type_counts[asset_type_enum] = count
    
    # Calculate average confidence
    assets = query.all()
    avg_confidence = sum(asset.confidence_score for asset in assets) / len(assets) if assets else 0
    
    # Calculate total area
    total_area = sum(asset.get_area_hectares() for asset in assets)
    
    return {
        "total_assets": total_assets,
        "assets_by_type": asset_type_counts,
        "average_confidence": avg_confidence,
        "total_area_hectares": total_area,
        "total_area_acres": total_area * 2.47105,
        "high_confidence_assets": high_confidence_assets,
        "high_confidence_percentage": high_confidence_assets / total_assets * 100 if total_assets > 0 else 0
    }