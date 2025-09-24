import pytest
import numpy as np
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient
from io import BytesIO

from app.services.ocr_service import OCRService
from app.services.ner_service import NERService
from app.services.document_processing_service import DocumentProcessingService


class TestOCRService:
    \"\"\"Test OCR service functionality.\"\"\"
    
    @pytest.fixture
    def ocr_service(self):
        \"\"\"Create OCR service instance.\"\"\"
        return OCRService()
    
    @pytest.fixture
    def sample_image_array(self):
        \"\"\"Create sample image array for testing.\"\"\"
        # Create a simple test image (white background with black text simulation)
        image = np.ones((100, 200, 3), dtype=np.uint8) * 255
        # Add some \"text\" areas (black rectangles)
        image[20:30, 20:80] = 0  # Simulate text
        image[40:50, 100:150] = 0  # Simulate more text
        return image
    
    def test_image_preprocessing(self, ocr_service, sample_image_array):
        \"\"\"Test image preprocessing pipeline.\"\"\"
        processed = ocr_service.preprocess_image(sample_image_array)
        
        # Should return numpy array
        assert isinstance(processed, np.ndarray)
        
        # Should be grayscale (2D array)
        assert len(processed.shape) == 2
        
        # Should be binary (only 0 and 255 values)
        unique_values = np.unique(processed)
        assert len(unique_values) <= 2
    
    @patch('pytesseract.image_to_data')
    def test_tesseract_extraction(self, mock_tesseract, ocr_service, sample_image_array):
        \"\"\"Test Tesseract OCR extraction.\"\"\"
        # Mock Tesseract response
        mock_tesseract.return_value = {
            'text': ['', 'Hello', 'World', ''],
            'conf': [0, 85, 90, 0],
            'left': [0, 10, 50, 100],
            'top': [0, 20, 20, 50],
            'width': [0, 30, 35, 0],
            'height': [0, 10, 10, 0]
        }
        
        result = ocr_service.extract_text_tesseract(sample_image_array)
        
        assert 'text' in result
        assert 'confidence' in result
        assert 'words' in result
        assert result['method'] == 'tesseract'
        assert 'Hello World' in result['text']
        assert len(result['words']) == 2  # Only words with confidence > 0
    
    def test_multi_engine_extraction(self, ocr_service, sample_image_array):
        \"\"\"Test multi-engine OCR extraction.\"\"\"
        with patch.object(ocr_service, 'extract_text_tesseract') as mock_tesseract, \\n             patch.object(ocr_service, 'extract_text_easyocr') as mock_easyocr:
            
            # Mock responses
            mock_tesseract.return_value = {
                'text': 'Tesseract result',
                'confidence': 0.8,
                'words': [],
                'method': 'tesseract'
            }
            
            mock_easyocr.return_value = {
                'text': 'EasyOCR result',
                'confidence': 0.9,
                'words': [],
                'method': 'easyocr'
            }
            
            result = ocr_service.extract_text_multi_engine(sample_image_array)
            
            # Should return the higher confidence result (EasyOCR)
            assert 'EasyOCR result' in result['text']
            assert result['confidence'] == 0.9
            assert 'multi_engine' in result['method']


class TestNERService:
    \"\"\"Test NER service functionality.\"\"\"
    
    @pytest.fixture
    def ner_service(self):
        \"\"\"Create NER service instance.\"\"\"
        return NERService()
    
    @pytest.fixture
    def sample_fra_text(self):
        \"\"\"Sample FRA document text for testing.\"\"\"
        return \"\"\"
        Forest Rights Act Claim Form
        
        Name: Ravi Kumar
        Father's Name: S/O Ram Kumar
        Village: Jharkhand Gram
        District: Ranchi
        State: Jharkhand
        Claim No: FRA2024001
        Area: 2.5 hectares
        Claim Type: IFR
        Survey No: 123/4, 125/6
        Submission Date: 15/01/2024
        \"\"\"
    
    def test_entity_extraction(self, ner_service, sample_fra_text):
        \"\"\"Test general entity extraction.\"\"\"
        entities = ner_service.extract_entities(sample_fra_text)
        
        assert isinstance(entities, dict)
        assert 'PERSON' in entities
        assert 'GPE' in entities  # Geopolitical entities
        assert 'DATE' in entities
    
    def test_fra_specific_extraction(self, ner_service, sample_fra_text):
        \"\"\"Test FRA-specific information extraction.\"\"\"
        fra_info = ner_service.extract_fra_specific_info(sample_fra_text)
        
        assert isinstance(fra_info, dict)
        
        # Check extracted fields
        assert fra_info.get('holder_name') == 'Ravi Kumar'
        assert fra_info.get('father_name') == 'Ram Kumar'
        assert fra_info.get('village') == 'Jharkhand Gram'
        assert fra_info.get('district') == 'Ranchi'
        assert fra_info.get('state') == 'Jharkhand'
        assert fra_info.get('claim_number') == 'FRA2024001'
        assert fra_info.get('area') == 2.5
        assert fra_info.get('area_unit') == 'hectares'
        assert fra_info.get('claim_type') == 'IFR'
        assert 'survey_numbers' in fra_info
        assert len(fra_info['survey_numbers']) == 2
    
    def test_data_validation(self, ner_service):
        \"\"\"Test extracted data validation.\"\"\"
        test_data = {
            'holder_name': 'John Doe',
            'village': 'Test Village',
            'district': 'Test District',
            'claim_number': 'FRA123456',
            'area': 3.0,
            'area_unit': 'hectares',
            'claim_type': 'IFR'
        }
        
        validation_result = ner_service.validate_extracted_data(test_data)
        
        assert 'validated_data' in validation_result
        assert 'confidence_scores' in validation_result
        assert 'overall_confidence' in validation_result
        
        # Should validate most fields
        validated = validation_result['validated_data']
        assert validated['holder_name'] == 'John Doe'
        assert validated['claim_number'] == 'FRA123456'
        assert validated['area'] == 3.0
        assert validated['claim_type'] == 'IFR'
    
    def test_complete_processing(self, ner_service, sample_fra_text):
        \"\"\"Test complete text processing pipeline.\"\"\"
        result = ner_service.process_text(sample_fra_text)
        
        assert 'entities' in result
        assert 'fra_info' in result
        assert 'validated_data' in result
        assert 'confidence_scores' in result
        assert 'overall_confidence' in result
        assert 'raw_text' in result
        
        # Should have reasonable confidence
        assert result['overall_confidence'] > 0.5


class TestDocumentProcessingAPI:
    \"\"\"Test document processing API endpoints.\"\"\"
    
    def test_upload_document(self, client: TestClient, auth_headers, sample_image):
        \"\"\"Test document upload endpoint.\"\"\"
        files = {
            'file': ('test.jpg', BytesIO(sample_image), 'image/jpeg')
        }
        
        response = client.post(
            \"/api/v1/documents/upload\",
            files=files,
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert 'job_id' in data
        assert data['file_name'] == 'test.jpg'
        assert data['status'] == 'PENDING'
    
    def test_upload_unsupported_file(self, client: TestClient, auth_headers):
        \"\"\"Test upload of unsupported file type.\"\"\"
        files = {
            'file': ('test.txt', BytesIO(b'test content'), 'text/plain')
        }
        
        response = client.post(
            \"/api/v1/documents/upload\",
            files=files,
            headers=auth_headers
        )
        
        assert response.status_code == 400
        assert 'not supported' in response.json()['detail']
    
    def test_upload_unauthorized(self, client: TestClient, sample_image):
        \"\"\"Test document upload without authentication.\"\"\"
        files = {
            'file': ('test.jpg', BytesIO(sample_image), 'image/jpeg')
        }
        
        response = client.post(
            \"/api/v1/documents/upload\",
            files=files
        )
        
        assert response.status_code == 403
    
    def test_get_processing_status_not_found(self, client: TestClient, auth_headers):
        \"\"\"Test getting status for non-existent job.\"\"\"
        response = client.get(
            \"/api/v1/documents/status/nonexistent-job-id\",
            headers=auth_headers
        )
        
        assert response.status_code == 404
    
    def test_validate_extracted_data(self, client: TestClient, auth_headers):
        \"\"\"Test data validation endpoint.\"\"\"
        test_data = {
            'holder_name': 'Test Holder',
            'village': 'Test Village',
            'claim_number': 'FRA123456',
            'area': 2.5,
            'claim_type': 'IFR'
        }
        
        response = client.post(
            \"/api/v1/documents/validate\",
            json=test_data,
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert 'valid' in data
        assert 'confidence' in data
        assert 'validated_data' in data
    
    def test_list_documents(self, client: TestClient, auth_headers):
        \"\"\"Test listing documents endpoint.\"\"\"
        response = client.get(
            \"/api/v1/documents/\",
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert 'total' in data
        assert 'documents' in data
        assert 'page' in data
        assert 'pages' in data


class TestDocumentProcessingService:
    \"\"\"Test document processing service.\"\"\"
    
    @pytest.fixture
    def doc_service(self):
        \"\"\"Create document processing service.\"\"\"
        return DocumentProcessingService()
    
    def test_file_type_detection(self, doc_service):
        \"\"\"Test file type detection.\"\"\"
        assert doc_service._get_file_type(\"test.pdf\") == \"pdf\"
        assert doc_service._get_file_type(\"image.jpg\") == \"jpg\"
        assert doc_service._get_file_type(\"document.PNG\") == \"png\"
    
    @patch('app.services.document_processing_service.process_document_task.delay')
    def test_create_processing_job(self, mock_task, doc_service, sample_image):
        \"\"\"Test creating a processing job.\"\"\"
        job_id = doc_service.create_processing_job(
            file_name=\"test.jpg\",
            file_content=sample_image,
            metadata={\"test\": \"metadata\"}
        )
        
        assert job_id is not None
        assert len(job_id) > 0
        
        # Should queue the task
        mock_task.assert_called_once_with(job_id)"