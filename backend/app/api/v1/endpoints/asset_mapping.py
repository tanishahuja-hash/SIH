"""
Asset Mapping API endpoints.

Provides endpoints for satellite image processing and asset detection.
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


# Pydantic models for API requests and responses
class CoordinateModel(BaseModel):
    """Coordinate model for bounding box."""
    min_longitude: float = Field(..., ge=-180, le=180, description="Minimum longitude")
    min_latitude: float = Field(..., ge=-90, le=90, description="Minimum latitude")
    max_longitude: float = Field(..., ge=-180, le=180, description="Maximum longitude")
    max_latitude: float = Field(..., ge=-90, le=90, description="Maximum latitude")
    
    def to_tuple(self) -> tuple:
        """Convert to tuple format (min_lon, min_lat, max_lon, max_lat)."""
        return (self.min_longitude, self.min_latitude, self.max_longitude, self.max_latitude)


class AssetAnalysisRequest(BaseModel):
    """Request model for asset analysis."""
    coordinates: CoordinateModel
    village_id: Optional[str] = None
    satellite_source: str = "unknown"
    priority: str = Field(default="normal", description="Processing priority: low, normal, high")


class ProcessingMetadata(BaseModel):
    """Processing metadata model."""
    processing_time_seconds: float
    num_tiles_processed: int
    satellite_source: str
    coordinates: List[float]
    model_versions: Dict[str, str]
    processing_timestamp: str
    tile_size: int


class ConfidenceSummary(BaseModel):
    """Confidence summary statistics."""
    mean_confidence: float
    min_confidence: float
    max_confidence: float
    std_confidence: float
    total_detections: int


class DetectedAssetResponse(BaseModel):
    """Response model for detected assets."""
    asset_type: str
    detection_method: str
    confidence_score: float
    source_model: str
    metadata: Dict[str, Any]
    bbox: Optional[List[float]] = None
    tile_index: Optional[int] = None


class AssetAnalysisResponse(BaseModel):
    """Response model for asset analysis."""
    job_id: str
    status: str
    assets: List[DetectedAssetResponse]
    processing_metadata: ProcessingMetadata
    confidence_summary: ConfidenceSummary
    message: str


class JobStatusResponse(BaseModel):
    """Response model for job status."""
    job_id: str
    status: str
    progress: Optional[float] = None
    message: str
    created_at: str
    completed_at: Optional[str] = None
    error: Optional[str] = None


class VillageAssetsResponse(BaseModel):
    """Response model for village assets."""
    village_id: str
    village_name: Optional[str]
    total_assets: int
    assets_by_type: Dict[str, int]
    assets: List[Dict[str, Any]]
    last_analysis_date: Optional[str]


# Background job processing functions
async def process_satellite_image_job(
    job_id: str,
    image_data: bytes,
    coordinates: tuple,
    village_id: Optional[str],
    satellite_source: str,
    user_id: str,
    db: Session
):
    """Background job for processing satellite imagery."""
    try:
        logger.info(f"Starting background job {job_id} for satellite image processing")
        
        # Update job status to processing
        await redis_client.set_hash(
            f"job:{job_id}",
            {
                "status": "processing",
                "progress": 0.1,
                "message": "Initializing image processing",
                "started_at": datetime.now().isoformat()
            },
            expire=3600  # 1 hour expiry
        )
        
        # Initialize asset mapping service
        asset_service = AssetMappingService(db)
        
        # Update progress
        await redis_client.set_hash(
            f"job:{job_id}",
            {
                "status": "processing",
                "progress": 0.3,
                "message": "Running computer vision models"
            },
            expire=3600
        )
        
        # Process the satellite image
        result = await asset_service.process_satellite_image(
            image_data=image_data,
            coordinates=coordinates,
            village_id=village_id,
            satellite_source=satellite_source
        )
        
        # Update progress
        await redis_client.set_hash(
            f"job:{job_id}",
            {
                "status": "processing",
                "progress": 0.8,
                "message": "Storing detected assets"
            },
            expire=3600
        )
        
        # Store detected assets in database if village_id is provided
        stored_assets = []
        if village_id and result['assets']:
            for asset_data in result['assets']:
                detected_asset = DetectedAsset(
                    asset_type=asset_data['asset_type'],
                    village_id=village_id,
                    confidence_score=asset_data['confidence_score'],
                    satellite_source=satellite_source,
                    detection_date=datetime.now(),
                    asset_metadata=asset_data.get('metadata', {})
                )
                db.add(detected_asset)
                stored_assets.append(detected_asset)
            
            db.commit()
            logger.info(f"Stored {len(stored_assets)} detected assets for village {village_id}")
        
        # Update job status to completed
        await redis_client.set_hash(
            f"job:{job_id}",
            {
                "status": "completed",
                "progress": 1.0,
                "message": "Image processing completed successfully",
                "completed_at": datetime.now().isoformat(),
                "result": result,
                "stored_assets_count": len(stored_assets)
            },
            expire=3600
        )
        
        logger.info(f"Background job {job_id} completed successfully")
        
    except Exception as e:
        logger.error(f"Background job {job_id} failed: {e}")
        
        # Update job status to failed
        await redis_client.set_hash(
            f"job:{job_id}",
            {
                "status": "failed",
                "progress": 0.0,
                "message": f"Image processing failed: {str(e)}",
                "error": str(e),
                "failed_at": datetime.now().isoformat()
            },
            expire=3600
        )


# API Endpoints
@router.post("/analyze", response_model=AssetAnalysisResponse)
async def analyze_satellite_image(
    background_tasks: BackgroundTasks,
    image_file: UploadFile = File(..., description="Satellite image file"),
    coordinates: str = Form(..., description="JSON string of coordinates"),
    village_id: Optional[str] = Form(None, description="Village ID for asset association"),
    satellite_source: str = Form("unknown", description="Source of satellite imagery"),
    priority: str = Form("normal", description="Processing priority"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Analyze satellite imagery for asset detection.
    
    This endpoint accepts satellite imagery and processes it using computer vision models
    to detect various assets like agriculture, forest, water bodies, and settlements.
    
    For large images, processing is done in the background and results can be retrieved
    using the job status endpoint.
    """
    try:
        logger.info(f"Asset analysis requested by user: {current_user.username}")
        
        # Validate file type
        if not image_file.content_type.startswith('image/'):
            raise HTTPException(
                status_code=400,
                detail="File must be an image"
            )
        
        # Parse coordinates
        import json
        try:
            coord_data = json.loads(coordinates)
            coord_model = CoordinateModel(**coord_data)
        except (json.JSONDecodeError, ValueError) as e:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid coordinates format: {e}"
            )
        
        # Read image data
        image_data = await image_file.read()
        
        # Check file size - if large, process in background
        file_size_mb = len(image_data) / (1024 * 1024)
        
        if file_size_mb > 10:  # Files larger than 10MB processed in background
            # Generate job ID
            job_id = f"asset_analysis_{uuid4()}"
            
            # Store job info in Redis
            await redis_client.set_hash(
                f"job:{job_id}",
                {
                    "status": "queued",
                    "progress": 0.0,
                    "message": "Job queued for processing",
                    "created_at": datetime.now().isoformat(),
                    "user_id": str(current_user.id),
                    "village_id": village_id,
                    "satellite_source": satellite_source,
                    "file_size_mb": file_size_mb
                },
                expire=3600  # 1 hour expiry
            )
            
            # Add background task
            background_tasks.add_task(
                process_satellite_image_job,
                job_id=job_id,
                image_data=image_data,
                coordinates=coord_model.to_tuple(),
                village_id=village_id,
                satellite_source=satellite_source,
                user_id=str(current_user.id),
                db=db
            )
            
            return AssetAnalysisResponse(
                job_id=job_id,
                status="queued",
                assets=[],
                processing_metadata=ProcessingMetadata(
                    processing_time_seconds=0.0,
                    num_tiles_processed=0,
                    satellite_source=satellite_source,
                    coordinates=list(coord_model.to_tuple()),
                    model_versions={},
                    processing_timestamp=datetime.now().isoformat(),
                    tile_size=512
                ),
                confidence_summary=ConfidenceSummary(
                    mean_confidence=0.0,
                    min_confidence=0.0,
                    max_confidence=0.0,
                    std_confidence=0.0,
                    total_detections=0
                ),
                message=f"Large image queued for background processing. Use job ID {job_id} to check status."
            )
        
        else:
            # Process immediately for smaller files
            asset_service = AssetMappingService(db)
            
            result = await asset_service.process_satellite_image(
                image_data=image_data,
                coordinates=coord_model.to_tuple(),
                village_id=village_id,
                satellite_source=satellite_source
            )
            
            # Convert assets to response format
            response_assets = []
            for asset in result['assets']:
                response_assets.append(DetectedAssetResponse(
                    asset_type=asset['asset_type'],
                    detection_method=asset['detection_method'],
                    confidence_score=asset['confidence_score'],
                    source_model=asset['source_model'],
                    metadata=asset['metadata'],
                    bbox=asset.get('bbox'),
                    tile_index=asset.get('tile_index')
                ))
            
            # Store detected assets in database if village_id is provided
            if village_id and result['assets']:
                for asset_data in result['assets']:
                    detected_asset = DetectedAsset(
                        asset_type=asset_data['asset_type'],
                        village_id=village_id,
                        confidence_score=asset_data['confidence_score'],
                        satellite_source=satellite_source,
                        detection_date=datetime.now(),
                        asset_metadata=asset_data.get('metadata', {})
                    )
                    db.add(detected_asset)
                
                db.commit()
                logger.info(f"Stored {len(result['assets'])} detected assets for village {village_id}")
            
            job_id = f"immediate_{uuid4()}"
            
            return AssetAnalysisResponse(
                job_id=job_id,
                status="completed",
                assets=response_assets,
                processing_metadata=ProcessingMetadata(**result['processing_metadata']),
                confidence_summary=ConfidenceSummary(**result['confidence_summary']),
                message="Image processing completed successfully"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in satellite image analysis: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error during image analysis: {str(e)}"
        )


@router.get("/job/{job_id}", response_model=JobStatusResponse)
async def get_job_status(
    job_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get the status of a background processing job.
    
    Returns the current status, progress, and results (if completed) of a 
    satellite image analysis job.
    """
    try:
        # Get job info from Redis
        job_info = await redis_client.get_hash(f"job:{job_id}")
        
        if not job_info:
            raise HTTPException(
                status_code=404,
                detail="Job not found or expired"
            )
        
        # Check if user has access to this job
        if job_info.get('user_id') != str(current_user.id):
            raise HTTPException(
                status_code=403,
                detail="Access denied to this job"
            )
        
        return JobStatusResponse(
            job_id=job_id,
            status=job_info['status'],
            progress=job_info.get('progress'),
            message=job_info['message'],
            created_at=job_info['created_at'],
            completed_at=job_info.get('completed_at'),
            error=job_info.get('error')
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting job status: {e}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


@router.get("/village/{village_id}", response_model=VillageAssetsResponse)
async def get_village_assets(
    village_id: str,
    asset_type: Optional[str] = None,
    confidence_threshold: float = 0.0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retrieve detected assets for a specific village.
    
    Returns all detected assets for the specified village with optional filtering
    by asset type and confidence threshold.
    """
    try:
        logger.info(f"Get village assets requested for village {village_id} by user: {current_user.username}")
        
        # Check if village exists
        village = db.query(Village).filter(Village.id == village_id).first()
        if not village:
            raise HTTPException(
                status_code=404,
                detail="Village not found"
            )
        
        # Build query
        query = db.query(DetectedAsset).filter(DetectedAsset.village_id == village_id)
        
        # Apply filters
        if asset_type:
            query = query.filter(DetectedAsset.asset_type == asset_type)
        
        if confidence_threshold > 0:
            query = query.filter(DetectedAsset.confidence_score >= confidence_threshold)
        
        # Get assets
        assets = query.limit(limit).all()
        
        # Calculate statistics
        total_assets = len(assets)
        assets_by_type = {}
        for asset_type_enum in AssetType:
            count = sum(1 for asset in assets if asset.asset_type == asset_type_enum.value)
            assets_by_type[asset_type_enum.value] = count
        
        # Get last analysis date
        last_analysis_date = None
        if assets:
            latest_asset = max(assets, key=lambda x: x.detection_date)
            last_analysis_date = latest_asset.detection_date.isoformat()
        
        # Convert assets to dict format
        assets_data = [asset.to_dict() for asset in assets]
        
        return VillageAssetsResponse(
            village_id=village_id,
            village_name=village.name,
            total_assets=total_assets,
            assets_by_type=assets_by_type,
            assets=assets_data,
            last_analysis_date=last_analysis_date
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting village assets: {e}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


@router.get("/statistics/processing")
async def get_processing_statistics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get asset mapping processing statistics.
    
    Returns statistics about the asset mapping service performance and usage.
    """
    try:
        # Initialize service to get stats
        asset_service = AssetMappingService(db)
        stats = asset_service.get_processing_stats()
        
        # Get database statistics
        total_assets = db.query(DetectedAsset).count()
        high_confidence_assets = db.query(DetectedAsset).filter(
            DetectedAsset.confidence_score >= 0.8
        ).count()
        
        # Get assets by type from database
        assets_by_type = {}
        for asset_type in AssetType:
            count = db.query(DetectedAsset).filter(
                DetectedAsset.asset_type == asset_type.value
            ).count()
            assets_by_type[asset_type.value] = count
        
        # Get recent processing jobs from Redis
        # This would require scanning Redis keys, simplified for now
        recent_jobs = 0  # Placeholder
        
        return {
            "processing_stats": stats,
            "database_stats": {
                "total_assets": total_assets,
                "high_confidence_assets": high_confidence_assets,
                "assets_by_type": assets_by_type
            },
            "recent_jobs": recent_jobs,
            "system_status": "operational"
        }
    
    except Exception as e:
        logger.error(f"Error getting processing statistics: {e}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


@router.delete("/job/{job_id}")
async def cancel_job(
    job_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Cancel a background processing job.
    
    Attempts to cancel a queued or running background job.
    """
    try:
        # Get job info from Redis
        job_info = await redis_client.get_hash(f"job:{job_id}")
        
        if not job_info:
            raise HTTPException(
                status_code=404,
                detail="Job not found or expired"
            )
        
        # Check if user has access to this job
        if job_info.get('user_id') != str(current_user.id):
            raise HTTPException(
                status_code=403,
                detail="Access denied to this job"
            )
        
        # Check if job can be cancelled
        if job_info['status'] in ['completed', 'failed']:
            raise HTTPException(
                status_code=400,
                detail="Cannot cancel completed or failed job"
            )
        
        # Update job status to cancelled
        await redis_client.set_hash(
            f"job:{job_id}",
            {
                **job_info,
                "status": "cancelled",
                "message": "Job cancelled by user",
                "cancelled_at": datetime.now().isoformat()
            },
            expire=3600
        )
        
        return {"message": "Job cancelled successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error cancelling job: {e}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )