import cv2
import numpy as np
import pytesseract
import easyocr
from PIL import Image
import logging
from typing import Dict, List, Tuple, Optional, Any
import tempfile
import os
from pathlib import Path
import fitz  # PyMuPDF
from app.core.config import settings

logger = logging.getLogger(__name__)


class OCRService:
    """OCR service for document text extraction."""
    
    def __init__(self):
        self.tesseract_path = settings.TESSERACT_PATH
        if self.tesseract_path:
            pytesseract.pytesseract.tesseract_cmd = self.tesseract_path
        
        # Initialize EasyOCR reader
        try:
            self.easyocr_reader = easyocr.Reader(['en', 'hi'], gpu=False)
        except Exception as e:
            logger.warning(f"Failed to initialize EasyOCR: {e}")
            self.easyocr_reader = None
    
    def preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """
        Preprocess image for better OCR results.
        
        Args:
            image: Input image as numpy array
            
        Returns:
            Preprocessed image
        """
        try:
            # Convert to grayscale if needed
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()
            
            # Noise removal
            denoised = cv2.medianBlur(gray, 5)
            
            # Thresholding to get image with only black and white
            thresh = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
            
            # Morphological operations to remove noise
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
            opening = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)
            
            # Invert if text is white on black background
            if np.mean(opening) > 127:
                opening = cv2.bitwise_not(opening)
            
            return opening
            
        except Exception as e:
            logger.error(f"Error in image preprocessing: {e}")
            return image
    
    def extract_text_tesseract(
        self, 
        image: np.ndarray, 
        language: str = 'eng+hin',
        config: str = '--psm 6'
    ) -> Dict[str, Any]:
        """
        Extract text using Tesseract OCR.
        
        Args:
            image: Input image
            language: OCR language (eng, hin, eng+hin)
            config: Tesseract configuration
            
        Returns:
            Dictionary containing extracted text and confidence
        """
        try:
            # Preprocess image
            processed_image = self.preprocess_image(image)
            
            # Extract text with confidence scores
            data = pytesseract.image_to_data(
                processed_image, 
                lang=language, 
                config=config,
                output_type=pytesseract.Output.DICT
            )
            
            # Filter out empty text and low confidence
            words = []
            confidences = []
            
            for i, text in enumerate(data['text']):
                conf = int(data['conf'][i])
                if text.strip() and conf > 0:
                    words.append({
                        'text': text.strip(),
                        'confidence': conf / 100.0,
                        'bbox': {
                            'x': data['left'][i],
                            'y': data['top'][i],
                            'width': data['width'][i],
                            'height': data['height'][i]
                        }
                    })
                    confidences.append(conf / 100.0)
            
            # Calculate overall confidence
            avg_confidence = np.mean(confidences) if confidences else 0.0
            
            # Join all text
            full_text = ' '.join([word['text'] for word in words])
            
            return {
                'text': full_text,
                'words': words,
                'confidence': avg_confidence,
                'method': 'tesseract'
            }
            
        except Exception as e:
            logger.error(f"Tesseract OCR error: {e}")
            return {
                'text': '',
                'words': [],
                'confidence': 0.0,
                'method': 'tesseract',
                'error': str(e)
            }
    
    def extract_text_easyocr(self, image: np.ndarray) -> Dict[str, Any]:
        """
        Extract text using EasyOCR.
        
        Args:
            image: Input image
            
        Returns:
            Dictionary containing extracted text and confidence
        """
        try:
            if not self.easyocr_reader:
                return {
                    'text': '',
                    'words': [],
                    'confidence': 0.0,
                    'method': 'easyocr',
                    'error': 'EasyOCR not available'
                }
            
            # Extract text
            results = self.easyocr_reader.readtext(image)
            
            words = []
            confidences = []
            
            for result in results:
                bbox, text, confidence = result
                
                if text.strip() and confidence > 0.1:
                    # Convert bbox to our format
                    x_coords = [point[0] for point in bbox]
                    y_coords = [point[1] for point in bbox]
                    
                    words.append({
                        'text': text.strip(),
                        'confidence': confidence,
                        'bbox': {
                            'x': min(x_coords),
                            'y': min(y_coords),
                            'width': max(x_coords) - min(x_coords),
                            'height': max(y_coords) - min(y_coords)
                        }
                    })
                    confidences.append(confidence)
            
            # Calculate overall confidence
            avg_confidence = np.mean(confidences) if confidences else 0.0
            
            # Join all text
            full_text = ' '.join([word['text'] for word in words])
            
            return {
                'text': full_text,
                'words': words,
                'confidence': avg_confidence,
                'method': 'easyocr'
            }
            
        except Exception as e:
            logger.error(f\"EasyOCR error: {e}\")
            return {
                'text': '',
                'words': [],
                'confidence': 0.0,
                'method': 'easyocr',
                'error': str(e)
            }
    
    def extract_text_from_pdf(self, pdf_path: str) -> List[Dict[str, Any]]:
        \"\"\"
        Extract text from PDF document.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            List of page results
        \"\"\"
        try:
            doc = fitz.open(pdf_path)
            pages_results = []
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                
                # Try text extraction first (for text-based PDFs)
                text = page.get_text()
                
                if text.strip():
                    # Text-based PDF
                    pages_results.append({
                        'page': page_num + 1,
                        'text': text.strip(),
                        'confidence': 1.0,
                        'method': 'pdf_text_extraction',
                        'words': []
                    })
                else:
                    # Image-based PDF, use OCR
                    # Convert page to image
                    mat = fitz.Matrix(2, 2)  # 2x zoom
                    pix = page.get_pixmap(matrix=mat)
                    img_data = pix.tobytes(\"ppm\")
                    
                    # Convert to opencv format
                    nparr = np.frombuffer(img_data, np.uint8)
                    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                    
                    # Apply OCR
                    ocr_result = self.extract_text_multi_engine(image)
                    ocr_result['page'] = page_num + 1
                    pages_results.append(ocr_result)
            
            doc.close()
            return pages_results
            
        except Exception as e:
            logger.error(f\"PDF processing error: {e}\")
            return [{
                'page': 1,
                'text': '',
                'confidence': 0.0,
                'method': 'pdf_processing',
                'error': str(e),
                'words': []
            }]
    
    def extract_text_multi_engine(
        self, 
        image: np.ndarray, 
        language: str = 'auto'
    ) -> Dict[str, Any]:
        \"\"\"
        Extract text using multiple OCR engines and return best result.
        
        Args:
            image: Input image
            language: Language code or 'auto'
            
        Returns:
            Best OCR result
        \"\"\"
        results = []
        
        # Determine language settings
        if language == 'auto':
            tesseract_lang = 'eng+hin'
        elif language == 'hi':
            tesseract_lang = 'hin'
        else:
            tesseract_lang = 'eng'
        
        # Try Tesseract
        tesseract_result = self.extract_text_tesseract(image, tesseract_lang)
        if tesseract_result['confidence'] > 0:
            results.append(tesseract_result)
        
        # Try EasyOCR
        easyocr_result = self.extract_text_easyocr(image)
        if easyocr_result['confidence'] > 0:
            results.append(easyocr_result)
        
        if not results:
            return {
                'text': '',
                'words': [],
                'confidence': 0.0,
                'method': 'multi_engine',
                'error': 'All OCR engines failed'
            }
        
        # Return result with highest confidence
        best_result = max(results, key=lambda x: x['confidence'])
        best_result['method'] = f\"multi_engine_{best_result['method']}\"
        
        return best_result
    
    def process_document(
        self, 
        file_path: str, 
        language: str = 'auto'
    ) -> Dict[str, Any]:
        \"\"\"
        Process a document (image or PDF) and extract text.
        
        Args:
            file_path: Path to document file
            language: Language for OCR
            
        Returns:
            Processing result with extracted text
        \"\"\"
        try:
            file_ext = Path(file_path).suffix.lower()
            
            if file_ext == '.pdf':
                # Process PDF
                pages_results = self.extract_text_from_pdf(file_path)
                
                # Combine all pages
                all_text = '\n\n'.join([page['text'] for page in pages_results if page['text']])
                avg_confidence = np.mean([page['confidence'] for page in pages_results])
                
                return {
                    'text': all_text,
                    'confidence': avg_confidence,
                    'pages': pages_results,
                    'total_pages': len(pages_results),
                    'method': 'pdf_processing'
                }
            
            else:
                # Process image
                image = cv2.imread(file_path)
                if image is None:
                    raise ValueError(f\"Could not load image: {file_path}\")
                
                result = self.extract_text_multi_engine(image, language)
                result['total_pages'] = 1
                result['pages'] = [result.copy()]
                
                return result
                
        except Exception as e:
            logger.error(f\"Document processing error: {e}\")
            return {
                'text': '',
                'confidence': 0.0,
                'pages': [],
                'total_pages': 0,
                'method': 'document_processing',
                'error': str(e)
            }


# Global OCR service instance
ocr_service = OCRService()