from sqlalchemy import Column, String, DateTime, Text, ForeignKey, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.types import DECIMAL
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from app.core.database import Base
import uuid
from enum import Enum


class ClaimType(str, Enum):
    """FRA claim types."""
    IFR = "IFR"  # Individual Forest Rights
    CFR = "CFR"  # Community Forest Rights


class ClaimStatus(str, Enum):
    """FRA claim status."""
    PENDING = "PENDING"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class FRAClaim(Base):
    """FRA (Forest Rights Act) claim model."""
    
    __tablename__ = "fra_claims"
    __table_args__ = (
        CheckConstraint("claim_type IN ('IFR', 'CFR')", name="check_claim_type"),
        CheckConstraint("status IN ('PENDING', 'UNDER_REVIEW', 'APPROVED', 'REJECTED')", name="check_status"),
        CheckConstraint("area_hectares > 0", name="check_positive_area"),
        {'schema': 'fra_atlas'}
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    claim_number = Column(String(100), unique=True, nullable=False, index=True)
    holder_name = Column(String(255), nullable=False, index=True)
    village_id = Column(UUID(as_uuid=True), ForeignKey("fra_atlas.villages.id"), nullable=False)
    claim_type = Column(String(10), nullable=False)
    area_hectares = Column(DECIMAL(10, 4), nullable=False)
    status = Column(String(20), nullable=False, default="PENDING", index=True)
    geometry = Column(Geometry('MULTIPOLYGON', srid=4326))
    submission_date = Column(DateTime(timezone=True))
    approval_date = Column(DateTime(timezone=True))
    rejection_reason = Column(Text)
    documents = Column(JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    village = relationship("Village", back_populates="fra_claims")
    scheme_eligibilities = relationship("SchemeEligibility", back_populates="fra_claim", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<FRAClaim(id={self.id}, claim_number={self.claim_number}, holder={self.holder_name}, status={self.status})>"
    
    @property
    def is_approved(self) -> bool:
        """Check if claim is approved."""
        return self.status == ClaimStatus.APPROVED
    
    @property
    def is_pending(self) -> bool:
        """Check if claim is pending."""
        return self.status == ClaimStatus.PENDING
    
    @property
    def area_acres(self) -> float:
        """Convert area from hectares to acres."""
        return float(self.area_hectares) * 2.47105
    
    @property
    def processing_duration_days(self) -> int:
        """Calculate processing duration in days."""
        if self.submission_date:
            end_date = self.approval_date or func.now()
            return (end_date - self.submission_date).days
        return 0
    
    def get_document_count(self) -> int:
        """Get number of uploaded documents."""
        if self.documents and isinstance(self.documents, dict):
            return len(self.documents.get('files', []))
        return 0
    
    def add_document(self, document_info: dict):
        """Add document information to the claim."""
        if not self.documents:
            self.documents = {'files': []}
        elif 'files' not in self.documents:
            self.documents['files'] = []
        
        self.documents['files'].append({
            'id': str(uuid.uuid4()),
            'filename': document_info.get('filename'),
            'upload_date': func.now().isoformat(),
            'file_type': document_info.get('file_type'),
            'file_size': document_info.get('file_size'),
            'status': 'uploaded'
        })
    
    def update_status(self, new_status: str, reason: str = None):
        """Update claim status with optional reason."""
        old_status = self.status
        self.status = new_status
        self.updated_at = func.now()
        
        if new_status == ClaimStatus.APPROVED:
            self.approval_date = func.now()
        elif new_status == ClaimStatus.REJECTED and reason:
            self.rejection_reason = reason
    
    def to_dict(self) -> dict:
        """Convert claim to dictionary for API responses."""
        return {
            'id': str(self.id),
            'claim_number': self.claim_number,
            'holder_name': self.holder_name,
            'village_id': str(self.village_id),
            'village_name': self.village.name if self.village else None,
            'claim_type': self.claim_type,
            'area_hectares': float(self.area_hectares),
            'area_acres': self.area_acres,
            'status': self.status,
            'submission_date': self.submission_date.isoformat() if self.submission_date else None,
            'approval_date': self.approval_date.isoformat() if self.approval_date else None,
            'rejection_reason': self.rejection_reason,
            'document_count': self.get_document_count(),
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }