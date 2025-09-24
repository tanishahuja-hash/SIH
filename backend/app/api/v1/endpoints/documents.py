from fastapi import APIRouter, File, UploadFile, HTTPException, status, Depends
from fastapi.security import HTTPBearer
from pydantic import BaseModel, UUID4
from typing import List, Optional
from sqlalchemy.orm import Session
import logging
import uuid

from app.core.database import get_db
from app.core.security import get_current_user, require_write, require_read
from app.models.user import User
from app.services.document_processing_service import document_processing_service

logger = logging.getLogger(__name__)
router = APIRouter()
security = HTTPBearer()


class DocumentUploadResponse(BaseModel):
    job_id: str
    file_name: str
    file_size: int
    status: str


class DocumentProcessingStatus(BaseModel):
    job_id: str
    status: str
    progress: Optional[float]
    message: Optional[str]
    confidence_score: Optional[float]
    extracted_data: Optional[dict]


class DocumentMetadata(BaseModel):
    document_type: str
    language: Optional[str] = "auto"
    village_id: Optional[UUID4]
    claim_type: Optional[str]


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    metadata: Optional[str] = None,
    current_user: User = Depends(require_write),
    db: Session = Depends(get_db)
):
    """Upload and queue document for OCR processing."""
    logger.info(f"Document upload: {file.filename} by user: {current_user.username}")
    
    # Validate file type
    allowed_types = ["application/pdf", "image/jpeg", "image/png", "image/tiff"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type {file.content_type} not supported. Allowed: {', '.join(allowed_types)}"
        )
    
    # Check file size
    content = await file.read()
    if len(content) > 50 * 1024 * 1024:  # 50MB limit
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds 50MB limit"
        )
    
    try:
        # Create processing job
        job_id = document_processing_service.create_processing_job(
            file_name=file.filename,
            file_content=content,
            metadata={'uploaded_by': str(current_user.id)} if metadata is None else {**eval(metadata), 'uploaded_by': str(current_user.id)}
        )
        
        logger.info(f"Created processing job: {job_id} for file: {file.filename}")
        
        return DocumentUploadResponse(
            job_id=job_id,
            file_name=file.filename,
            file_size=len(content),
            status="PENDING"
        )
        
    except Exception as e:
        logger.error(f"Error creating processing job: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create processing job"
        )


@router.get("/status/{job_id}", response_model=DocumentProcessingStatus)
async def get_processing_status(
    job_id: str,
    current_user: User = Depends(require_read)
):
    """Get document processing status."""
    logger.info(f"Status check for job: {job_id} by user: {current_user.username}")
    
    status_info = document_processing_service.get_job_status(job_id)
    
    if not status_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Processing job not found"
        )
    
    return DocumentProcessingStatus(
        job_id=job_id,
        status=status_info['status'],
        progress=status_info.get('progress'),
        message=status_info.get('message'),
        confidence_score=status_info.get('confidence_score'),
        extracted_data=status_info.get('extracted_data')
    )


@router.get("/results/{job_id}")
async def get_processing_results(
    job_id: str,
    current_user: User = Depends(require_read)
):
    """Get document processing results."""
    logger.info(f"Results requested for job: {job_id} by user: {current_user.username}")
    
    results = document_processing_service.get_job_results(job_id)
    
    if not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Processing job not found"
        )
    
    if results.get('status') != 'COMPLETED':
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Job not completed. Status: {results.get('status')}"
        )
    
    return results


@router.post("/validate")
async def validate_extracted_data(
    data: dict,
    current_user: User = Depends(require_write)
):
    """Validate and correct extracted document data."""
    logger.info(f"Data validation requested by user: {current_user.username}")
    
    # Import NER service for validation
    from app.services.ner_service import ner_service
    
    try:
        validation_result = ner_service.validate_extracted_data(data)
        
        return {
            "valid": validation_result['overall_confidence'] > 0.7,
            "corrections": [],  # Could add specific correction suggestions
            "confidence": validation_result['overall_confidence'],
            "field_confidences": validation_result['confidence_scores'],
            "validated_data": validation_result['validated_data']
        }
        
    except Exception as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Validation failed"
        )


@router.get("/")
async def list_documents(
    skip: int = 0,
    limit: int = 20,
    status_filter: Optional[str] = None,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """List processed documents with pagination."""
    logger.info(f"List documents: skip={skip}, limit={limit} by user: {current_user.username}")
    
    # Import model for querying
    from app.models.document_processing_job import DocumentProcessingJob
    
    try:
        query = db.query(DocumentProcessingJob)
        
        # Apply status filter
        if status_filter:
            query = query.filter(DocumentProcessingJob.status == status_filter)
        
        # Get total count
        total = query.count()
        
        # Apply pagination and get results
        jobs = query.offset(skip).limit(limit).order_by(DocumentProcessingJob.created_at.desc()).all()
        
        documents = [job.to_dict() for job in jobs]
        
        return {
            "total": total,
            "documents": documents,
            "page": skip // limit + 1,
            "pages": (total + limit - 1) // limit
        }
        
    except Exception as e:
        logger.error(f"Error listing documents: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list documents"
        )