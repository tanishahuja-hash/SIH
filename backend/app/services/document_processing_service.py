from celery import Celery
from celery.result import AsyncResult
import os
import uuid
import logging
from typing import Dict, Any, Optional
from pathlib import Path
import tempfile
import shutil

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.document_processing_job import DocumentProcessingJob
from app.services.ocr_service import ocr_service
from app.services.ner_service import ner_service

logger = logging.getLogger(__name__)

# Create Celery app
celery_app = Celery(
    "fra_atlas",
    broker=settings.RABBITMQ_URL,
    backend=settings.REDIS_URL,
    include=['app.services.document_processing_service']
)

# Celery configuration
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    worker_max_tasks_per_child=1000,
)


class DocumentProcessingService:
    """Service for managing document processing jobs."""
    
    def __init__(self):
        self.upload_dir = Path("uploads")
        self.upload_dir.mkdir(exist_ok=True)
        
        self.temp_dir = Path("temp")
        self.temp_dir.mkdir(exist_ok=True)
    
    def create_processing_job(
        self, 
        file_name: str, 
        file_content: bytes,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Create a new document processing job.
        
        Args:
            file_name: Original file name
            file_content: File content as bytes
            metadata: Optional metadata
            
        Returns:
            Job ID
        """
        try:
            # Generate unique job ID
            job_id = str(uuid.uuid4())
            
            # Save file to upload directory
            file_path = self.upload_dir / f"{job_id}_{file_name}"
            with open(file_path, 'wb') as f:
                f.write(file_content)
            
            # Create database record
            db = SessionLocal()
            try:
                processing_job = DocumentProcessingJob(
                    job_id=job_id,
                    file_name=file_name,
                    file_path=str(file_path),
                    file_type=self._get_file_type(file_name),
                    status="PENDING"
                )
                
                db.add(processing_job)
                db.commit()
                db.refresh(processing_job)
                
                logger.info(f"Created processing job: {job_id} for file: {file_name}")
                
                # Queue processing task
                process_document_task.delay(job_id)
                
                return job_id
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error creating processing job: {e}")
            raise
    
    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get processing job status.
        
        Args:
            job_id: Job identifier
            
        Returns:
            Job status information
        """
        try:
            db = SessionLocal()
            try:
                job = db.query(DocumentProcessingJob).filter(
                    DocumentProcessingJob.job_id == job_id
                ).first()
                
                if not job:
                    return None
                
                return job.get_processing_summary()
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error getting job status: {e}")
            return None
    
    def get_job_results(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get processing job results.
        
        Args:
            job_id: Job identifier
            
        Returns:
            Job results
        """
        try:
            db = SessionLocal()
            try:
                job = db.query(DocumentProcessingJob).filter(
                    DocumentProcessingJob.job_id == job_id
                ).first()
                
                if not job:
                    return None
                
                if job.status != "COMPLETED":
                    return {
                        "job_id": job_id,
                        "status": job.status,
                        "error": job.error_message if job.status == "FAILED" else None
                    }
                
                return job.to_dict()
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error getting job results: {e}")
            return None
    
    def _get_file_type(self, file_name: str) -> str:
        """Get file type from file name."""
        return Path(file_name).suffix.lower().lstrip('.')


@celery_app.task(bind=True)
def process_document_task(self, job_id: str):
    """
    Celery task for processing documents.
    
    Args:
        job_id: Processing job identifier
    """
    db = SessionLocal()
    try:
        # Get job from database
        job = db.query(DocumentProcessingJob).filter(
            DocumentProcessingJob.job_id == job_id
        ).first()
        
        if not job:
            logger.error(f"Job not found: {job_id}")
            return
        
        # Update job status
        job.start_processing()
        db.commit()
        
        logger.info(f"Starting document processing for job: {job_id}")
        
        # Process the document
        file_path = job.file_path
        
        # Step 1: OCR Processing
        self.update_state(
            state='PROGRESS',
            meta={'current': 1, 'total': 3, 'status': 'Running OCR...'}
        )
        
        ocr_result = ocr_service.process_document(file_path, language='auto')
        
        if not ocr_result['text'] or ocr_result['confidence'] < 0.3:
            error_msg = f"OCR failed or low confidence: {ocr_result.get('confidence', 0)}"
            job.fail_processing(error_msg)
            db.commit()
            logger.error(f"OCR failed for job {job_id}: {error_msg}")
            return
        
        # Step 2: NER Processing
        self.update_state(
            state='PROGRESS',
            meta={'current': 2, 'total': 3, 'status': 'Extracting entities...'}
        )
        
        ner_result = ner_service.process_text(ocr_result['text'])
        
        # Step 3: Combine results and validate
        self.update_state(
            state='PROGRESS',
            meta={'current': 3, 'total': 3, 'status': 'Finalizing results...'}
        )
        
        # Combine OCR and NER results
        final_result = {
            'ocr_result': {
                'text': ocr_result['text'],
                'confidence': ocr_result['confidence'],
                'method': ocr_result.get('method', 'unknown'),
                'pages': ocr_result.get('pages', [])
            },
            'ner_result': {
                'entities': ner_result['entities'],
                'fra_info': ner_result['fra_info'],
                'validated_data': ner_result['validated_data']
            },
            'extracted_fields': ner_result['validated_data'],
            'confidence_scores': ner_result['confidence_scores'],
            'processing_metadata': {
                'total_pages': ocr_result.get('total_pages', 1),
                'file_type': job.file_type,
                'processing_time': None  # Will be calculated
            }
        }
        
        # Calculate overall confidence
        ocr_confidence = ocr_result['confidence']
        ner_confidence = ner_result['overall_confidence']
        overall_confidence = (ocr_confidence + ner_confidence) / 2
        
        # Complete the job
        job.complete_processing(final_result, overall_confidence)
        db.commit()
        
        logger.info(f"Document processing completed for job: {job_id} with confidence: {overall_confidence}")
        
        # Clean up temporary files if needed
        try:
            if job.file_path and Path(job.file_path).exists():
                # Keep the file for now, can be cleaned up later by a cleanup task
                pass
        except Exception as e:
            logger.warning(f"Cleanup warning for job {job_id}: {e}")
        
        return {
            'job_id': job_id,
            'status': 'COMPLETED',
            'confidence': overall_confidence,
            'extracted_fields': final_result['extracted_fields']
        }
        
    except Exception as e:
        logger.error(f"Error processing document for job {job_id}: {e}")
        
        # Update job status to failed
        try:
            job = db.query(DocumentProcessingJob).filter(
                DocumentProcessingJob.job_id == job_id
            ).first()
            if job:
                job.fail_processing(str(e))
                db.commit()
        except Exception as db_error:
            logger.error(f"Error updating job status: {db_error}")
        
        # Re-raise the exception for Celery
        raise
        
    finally:
        db.close()


@celery_app.task
def cleanup_old_files():
    """
    Cleanup old uploaded files.
    """
    try:
        logger.info("Starting cleanup of old files")
        
        upload_dir = Path("uploads")
        temp_dir = Path("temp")
        
        # Clean up files older than 7 days
        import time
        cutoff_time = time.time() - (7 * 24 * 60 * 60)  # 7 days
        
        for directory in [upload_dir, temp_dir]:
            if directory.exists():
                for file_path in directory.iterdir():
                    if file_path.is_file() and file_path.stat().st_mtime < cutoff_time:
                        try:
                            file_path.unlink()
                            logger.info(f"Deleted old file: {file_path}")
                        except Exception as e:
                            logger.warning(f"Could not delete file {file_path}: {e}")
        
        logger.info("Cleanup completed")
        
    except Exception as e:
        logger.error(f"Error during cleanup: {e}")


@celery_app.task
def health_check():
    """
    Health check task for monitoring.
    """
    try:
        # Test database connection
        db = SessionLocal()
        try:
            db.execute("SELECT 1")
            db_status = "healthy"
        except Exception as e:
            db_status = f"unhealthy: {e}"
        finally:
            db.close()
        
        # Test file system
        test_file = Path("temp") / "health_check.txt"
        try:
            test_file.write_text("health check")
            test_file.unlink()
            fs_status = "healthy"
        except Exception as e:
            fs_status = f"unhealthy: {e}"
        
        return {
            "status": "healthy" if db_status == "healthy" and fs_status == "healthy" else "unhealthy",
            "database": db_status,
            "filesystem": fs_status,
            "timestamp": time.time()
        }
        
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": time.time()
        }


# Global service instance
document_processing_service = DocumentProcessingService()