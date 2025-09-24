from sqlalchemy import Column, String, DateTime, Float, Text, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
from app.core.database import Base
import uuid
from enum import Enum


class ProcessingStatus(str, Enum):
    """Document processing job status."""
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class DocumentProcessingJob(Base):
    """Document processing job model for OCR and data extraction tracking."""
    
    __tablename__ = "document_processing_jobs"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')", name="check_status"),
        CheckConstraint("confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)", name="check_confidence_range"),
        {'schema': 'fra_atlas'}
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(String(255), unique=True, nullable=False, index=True)
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(500))
    file_type = Column(String(50))
    status = Column(String(20), nullable=False, default="PENDING", index=True)
    confidence_score = Column(Float)
    extracted_data = Column(JSONB)
    error_message = Column(Text)
    processing_started_at = Column(DateTime(timezone=True))
    processing_completed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<DocumentProcessingJob(id={self.id}, job_id={self.job_id}, status={self.status}, file={self.file_name})>"
    
    @property
    def is_completed(self) -> bool:
        """Check if processing is completed successfully."""
        return self.status == ProcessingStatus.COMPLETED
    
    @property
    def is_failed(self) -> bool:
        """Check if processing failed."""
        return self.status == ProcessingStatus.FAILED
    
    @property
    def is_processing(self) -> bool:
        """Check if currently processing."""
        return self.status == ProcessingStatus.PROCESSING
    
    @property
    def processing_duration_seconds(self) -> float:
        """Get processing duration in seconds."""
        if self.processing_started_at and self.processing_completed_at:
            return (self.processing_completed_at - self.processing_started_at).total_seconds()
        elif self.processing_started_at:
            return (func.now() - self.processing_started_at).total_seconds()
        return 0.0
    
    @property
    def confidence_percentage(self) -> float:
        """Get confidence score as percentage."""
        return self.confidence_score * 100 if self.confidence_score else 0.0
    
    def start_processing(self):
        """Mark job as started processing."""
        self.status = ProcessingStatus.PROCESSING
        self.processing_started_at = func.now()
        self.error_message = None
    
    def complete_processing(self, extracted_data: dict, confidence_score: float = None):
        """Mark job as completed with results."""
        self.status = ProcessingStatus.COMPLETED
        self.processing_completed_at = func.now()
        self.extracted_data = extracted_data
        self.confidence_score = confidence_score
        self.error_message = None
    
    def fail_processing(self, error_message: str):
        """Mark job as failed with error message."""
        self.status = ProcessingStatus.FAILED
        self.processing_completed_at = func.now()
        self.error_message = error_message
    
    def get_extracted_field(self, field_name: str, default=None):
        """Get a specific extracted field value."""
        if self.extracted_data and isinstance(self.extracted_data, dict):
            return self.extracted_data.get(field_name, default)
        return default
    
    def add_extracted_field(self, field_name: str, value, confidence: float = None):
        """Add an extracted field to the results."""
        if not self.extracted_data:
            self.extracted_data = {}
        
        field_data = {'value': value}
        if confidence is not None:
            field_data['confidence'] = confidence
        
        self.extracted_data[field_name] = field_data
    
    def get_processing_summary(self) -> dict:
        """Get a summary of the processing job."""
        return {
            'job_id': self.job_id,
            'file_name': self.file_name,
            'file_type': self.file_type,
            'status': self.status,
            'confidence_score': self.confidence_score,
            'confidence_percentage': self.confidence_percentage,
            'processing_duration_seconds': self.processing_duration_seconds,
            'extracted_fields_count': len(self.extracted_data) if self.extracted_data else 0,
            'created_at': self.created_at.isoformat(),
            'processing_started_at': self.processing_started_at.isoformat() if self.processing_started_at else None,
            'processing_completed_at': self.processing_completed_at.isoformat() if self.processing_completed_at else None,
            'error_message': self.error_message
        }
    
    def to_dict(self) -> dict:
        """Convert job to dictionary for API responses."""
        result = self.get_processing_summary()
        result['extracted_data'] = self.extracted_data
        return result
    
    @classmethod
    def get_status_description(cls, status: str) -> str:
        """Get human-readable description of processing status."""
        descriptions = {
            ProcessingStatus.PENDING: "Waiting to be processed",
            ProcessingStatus.PROCESSING: "Currently being processed",
            ProcessingStatus.COMPLETED: "Processing completed successfully",
            ProcessingStatus.FAILED: "Processing failed"
        }
        return descriptions.get(status, status)