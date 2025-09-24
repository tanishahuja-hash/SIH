from sqlalchemy import Column, String, DateTime, Float, ForeignKey, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from app.core.database import Base
import uuid
from enum import Enum


class AssetType(str, Enum):
    """Types of detected assets."""
    AGRICULTURE = "AGRICULTURE"
    FOREST = "FOREST"
    WATER_BODY = "WATER_BODY"
    SETTLEMENT = "SETTLEMENT"
    INFRASTRUCTURE = "INFRASTRUCTURE"


class DetectedAsset(Base):
    """Detected asset model for satellite imagery analysis."""
    
    __tablename__ = "detected_assets"
    __table_args__ = (
        CheckConstraint("asset_type IN ('AGRICULTURE', 'FOREST', 'WATER_BODY', 'SETTLEMENT', 'INFRASTRUCTURE')", name="check_asset_type"),
        CheckConstraint("confidence_score >= 0 AND confidence_score <= 1", name="check_confidence_range"),
        {'schema': 'fra_atlas'}
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asset_type = Column(String(50), nullable=False, index=True)
    village_id = Column(UUID(as_uuid=True), ForeignKey("fra_atlas.villages.id"), nullable=False)
    detection_date = Column(DateTime(timezone=True), server_default=func.now())
    confidence_score = Column(Float, nullable=False)
    geometry = Column(Geometry('MULTIPOLYGON', srid=4326))
    satellite_source = Column(String(50))
    image_date = Column(DateTime(timezone=True))
    asset_metadata = Column(JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    village = relationship("Village", back_populates="detected_assets")
    
    def __repr__(self):
        return f"<DetectedAsset(id={self.id}, type={self.asset_type}, village={self.village.name if self.village else None}, confidence={self.confidence_score})>"
    
    @property
    def is_high_confidence(self) -> bool:
        """Check if detection has high confidence (>= 0.8)."""
        return self.confidence_score >= 0.8
    
    @property
    def confidence_percentage(self) -> float:
        """Get confidence as percentage."""
        return self.confidence_score * 100
    
    def get_area_hectares(self) -> float:
        """Calculate area of detected asset in hectares."""
        # This would typically use PostGIS functions
        # For now, returning placeholder
        if self.asset_metadata and 'area_hectares' in self.asset_metadata:
            return self.asset_metadata['area_hectares']
        return 0.0
    
    def get_area_acres(self) -> float:
        """Calculate area of detected asset in acres."""
        return self.get_area_hectares() * 2.47105
    
    def add_metadata(self, key: str, value):
        """Add metadata information."""
        if not self.asset_metadata:
            self.asset_metadata = {}
        self.asset_metadata[key] = value
    
    def get_detection_summary(self) -> dict:
        """Get summary of detection information."""
        return {
            'asset_type': self.asset_type,
            'confidence': self.confidence_percentage,
            'area_hectares': self.get_area_hectares(),
            'area_acres': self.get_area_acres(),
            'detection_date': self.detection_date.isoformat() if self.detection_date else None,
            'satellite_source': self.satellite_source,
            'village': self.village.name if self.village else None,
            'high_confidence': self.is_high_confidence
        }
    
    @classmethod
    def get_asset_type_description(cls, asset_type: str) -> str:
        """Get human-readable description of asset type."""
        descriptions = {
            AssetType.AGRICULTURE: "Agricultural Land",
            AssetType.FOREST: "Forest Cover",
            AssetType.WATER_BODY: "Water Body",
            AssetType.SETTLEMENT: "Settlement Area",
            AssetType.INFRASTRUCTURE: "Infrastructure"
        }
        return descriptions.get(asset_type, asset_type)
    
    def to_dict(self) -> dict:
        """Convert asset to dictionary for API responses."""
        return {
            'id': str(self.id),
            'asset_type': self.asset_type,
            'asset_type_description': self.get_asset_type_description(self.asset_type),
            'village_id': str(self.village_id),
            'village_name': self.village.name if self.village else None,
            'confidence_score': self.confidence_score,
            'confidence_percentage': self.confidence_percentage,
            'area_hectares': self.get_area_hectares(),
            'area_acres': self.get_area_acres(),
            'detection_date': self.detection_date.isoformat() if self.detection_date else None,
            'image_date': self.image_date.isoformat() if self.image_date else None,
            'satellite_source': self.satellite_source,
            'metadata': self.asset_metadata,
            'high_confidence': self.is_high_confidence,
            'created_at': self.created_at.isoformat()
        }