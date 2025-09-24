import spacy
import re
import logging
from typing import Dict, List, Tuple, Optional, Any
from datetime import datetime
from app.core.config import settings

logger = logging.getLogger(__name__)


class NERService:
    """Named Entity Recognition service for FRA document processing."""
    
    def __init__(self):
        self.model_name = settings.SPACY_MODEL
        try:
            self.nlp = spacy.load(self.model_name)
        except OSError:
            logger.warning(f"SpaCy model {self.model_name} not found, downloading...")
            spacy.cli.download(self.model_name)
            self.nlp = spacy.load(self.model_name)
        
        # Add custom FRA-specific patterns
        self._add_custom_patterns()
    
    def _add_custom_patterns(self):
        """Add custom patterns for FRA-specific entities."""
        try:
            # Add custom entity patterns using spaCy's EntityRuler
            ruler = self.nlp.add_pipe("entity_ruler", before="ner")
            
            patterns = [
                # FRA Claim patterns
                {"label": "CLAIM_NUMBER", "pattern": [{"TEXT": {"REGEX": r"FRA[-_]?\d{4,8}"}}]},
                {"label": "CLAIM_NUMBER", "pattern": [{"TEXT": {"REGEX": r"FR[-_]?\d{4,8}"}}]},
                
                # Area patterns
                {"label": "AREA", "pattern": [{"TEXT": {"REGEX": r"\d+\.?\d*"}}, {"LOWER": {"IN": ["hectare", "hectares", "acre", "acres", "ha"]}}]},
                
                # Village patterns (common Indian village name patterns)
                {"label": "VILLAGE", "pattern": [{"TEXT": {"REGEX": r"[A-Z][a-z]+(pur|ganj|abad|nagar|gram)"}}, {"LOWER": "village"}]},
                
                # Survey numbers
                {"label": "SURVEY_NUMBER", "pattern": [{"LOWER": "survey"}, {"LOWER": "no"}, {"TEXT": {"REGEX": r"\d+(/\d+)?"}}]},
                {"label": "SURVEY_NUMBER", "pattern": [{"LOWER": "sy"}, {"LOWER": "no"}, {"TEXT": {"REGEX": r"\d+(/\d+)?"}}]},
                
                # Forest types
                {"label": "FOREST_TYPE", "pattern": [{"LOWER": {"IN": ["reserved", "protected", "community"]}}]},
                
                # Dates
                {"label": "DATE", "pattern": [{"TEXT": {"REGEX": r"\d{1,2}[-/]\d{1,2}[-/]\d{2,4}"}}]},
                
                # Father's name patterns (common in Indian documents)
                {"label": "FATHER_NAME", "pattern": [{"LOWER": {"IN": ["s/o", "son", "d/o", "daughter"]}}, {"LOWER": "of"}, {"IS_ALPHA": True}]},
            ]
            
            ruler.add_patterns(patterns)
            
        except Exception as e:
            logger.warning(f"Failed to add custom patterns: {e}")
    
    def extract_entities(self, text: str) -> Dict[str, Any]:
        """
        Extract named entities from text.
        
        Args:
            text: Input text
            
        Returns:
            Dictionary containing extracted entities
        """
        try:
            doc = self.nlp(text)
            
            entities = {
                'PERSON': [],
                'ORG': [],
                'GPE': [],  # Geopolitical entities (places)
                'DATE': [],
                'MONEY': [],
                'QUANTITY': [],
                'CLAIM_NUMBER': [],
                'AREA': [],
                'VILLAGE': [],
                'SURVEY_NUMBER': [],
                'FOREST_TYPE': [],
                'FATHER_NAME': []
            }
            
            # Extract standard entities
            for ent in doc.ents:
                if ent.label_ in entities:
                    entities[ent.label_].append({
                        'text': ent.text.strip(),
                        'start': ent.start_char,
                        'end': ent.end_char,
                        'confidence': 1.0,  # SpaCy doesn't provide confidence scores
                        'label': ent.label_
                    })
            
            # Remove duplicates
            for label in entities:
                seen = set()
                unique_entities = []
                for entity in entities[label]:
                    entity_key = (entity['text'].lower(), entity['label'])
                    if entity_key not in seen:
                        seen.add(entity_key)
                        unique_entities.append(entity)
                entities[label] = unique_entities
            
            return entities
            
        except Exception as e:
            logger.error(f"NER extraction error: {e}")
            return {}
    
    def extract_fra_specific_info(self, text: str) -> Dict[str, Any]:
        """
        Extract FRA-specific information using pattern matching.
        
        Args:
            text: Input text
            
        Returns:
            Dictionary containing FRA-specific extracted information
        """
        try:
            fra_info = {
                'holder_name': None,
                'father_name': None,
                'village': None,
                'district': None,
                'state': None,
                'claim_number': None,
                'area': None,
                'area_unit': None,
                'survey_numbers': [],
                'forest_type': None,
                'claim_type': None,
                'submission_date': None,
                'approval_date': None
            }
            
            # Clean text
            text_clean = re.sub(r'\s+', ' ', text.strip())
            
            # Extract holder name (usually after "Name:" or "Applicant:")
            name_patterns = [
                r'(?:Name\s*:\s*|Applicant\s*:\s*|Holder\s*:\s*)([A-Za-z\s]+?)(?:\n|\s{2,}|Father)',
                r'(?:श्री|श्रीमती|Mr\.|Mrs\.|Ms\.)\s+([A-Za-z\s]+?)(?:\n|\s{2,})',
            ]
            
            for pattern in name_patterns:
                match = re.search(pattern, text_clean, re.IGNORECASE)
                if match:
                    fra_info['holder_name'] = match.group(1).strip()
                    break
            
            # Extract father's name
            father_patterns = [
                r'(?:Father\\'s?\\s*Name\\s*:\\s*|S/O\\s*|Son\\s*of\\s*|D/O\\s*|Daughter\\s*of\\s*)([A-Za-z\\s]+?)(?:\n|\\s{2,})',
                r'(?:पिता\\s*का\\s*नाम\\s*:\\s*)([A-Za-z\\s]+?)(?:\n|\\s{2,})'
            ]
            
            for pattern in father_patterns:
                match = re.search(pattern, text_clean, re.IGNORECASE)
                if match:
                    fra_info['father_name'] = match.group(1).strip()
                    break
            
            # Extract village
            village_patterns = [
                r'(?:Village\\s*:\\s*|ग्राम\\s*:\\s*)([A-Za-z\\s]+?)(?:\n|\\s{2,}|,)',
                r'(?:Gram\\s*:\\s*)([A-Za-z\\s]+?)(?:\n|\\s{2,}|,)'
            ]
            
            for pattern in village_patterns:
                match = re.search(pattern, text_clean, re.IGNORECASE)
                if match:
                    fra_info['village'] = match.group(1).strip()
                    break
            
            # Extract district
            district_patterns = [
                r'(?:District\\s*:\\s*|जिला\\s*:\\s*)([A-Za-z\\s]+?)(?:\n|\\s{2,}|,)',
                r'(?:Distt\\.?\\s*:\\s*)([A-Za-z\\s]+?)(?:\n|\\s{2,}|,)'
            ]
            
            for pattern in district_patterns:
                match = re.search(pattern, text_clean, re.IGNORECASE)
                if match:
                    fra_info['district'] = match.group(1).strip()
                    break
            
            # Extract state
            state_patterns = [
                r'(?:State\\s*:\\s*|राज्य\\s*:\\s*)([A-Za-z\\s]+?)(?:\n|\\s{2,}|,)'
            ]
            
            for pattern in state_patterns:
                match = re.search(pattern, text_clean, re.IGNORECASE)
                if match:
                    fra_info['state'] = match.group(1).strip()
                    break
            
            # Extract claim number
            claim_patterns = [
                r'(?:Claim\\s*No\\.?\\s*:\\s*|Application\\s*No\\.?\\s*:\\s*|FRA\\s*No\\.?\\s*:\\s*)(FRA[-_]?\\d{4,8}|FR[-_]?\\d{4,8}|\\d{4,8})',
                r'(FRA[-_]?\\d{4,8}|FR[-_]?\\d{4,8})'
            ]
            
            for pattern in claim_patterns:
                match = re.search(pattern, text_clean, re.IGNORECASE)
                if match:
                    fra_info['claim_number'] = match.group(1).strip()
                    break
            
            # Extract area
            area_patterns = [
                r'(?:Area\\s*:\\s*|क्षेत्रफल\\s*:\\s*)(\\d+\\.?\\d*)\\s*(hectare[s]?|acre[s]?|हेक्टेयर|एकड़)',
                r'(\\d+\\.?\\d*)\\s*(hectare[s]?|acre[s]?|ha|हेक्टेयर|एकड़)'
            ]
            
            for pattern in area_patterns:
                match = re.search(pattern, text_clean, re.IGNORECASE)
                if match:
                    fra_info['area'] = float(match.group(1))
                    unit = match.group(2).lower()
                    if 'hectare' in unit or 'ha' in unit or 'हेक्टेयर' in unit:
                        fra_info['area_unit'] = 'hectares'
                    else:
                        fra_info['area_unit'] = 'acres'
                    break
            
            # Extract survey numbers
            survey_patterns = [
                r'(?:Survey\\s*No\\.?\\s*:\\s*|Sy\\.?\\s*No\\.?\\s*:\\s*|खसरा\\s*नं\\.?\\s*:\\s*)(\\d+(?:/\\d+)?(?:\\s*,\\s*\\d+(?:/\\d+)?)*)',
            ]
            
            for pattern in survey_patterns:
                matches = re.finditer(pattern, text_clean, re.IGNORECASE)
                for match in matches:
                    survey_nos = [s.strip() for s in match.group(1).split(',')]
                    fra_info['survey_numbers'].extend(survey_nos)
            
            # Extract forest type
            forest_patterns = [
                r'(?:Forest\\s*Type\\s*:\\s*|वन\\s*प्रकार\\s*:\\s*)(Reserved|Protected|Community|आरक्षित|संरक्षित|सामुदायिक)'
            ]
            
            for pattern in forest_patterns:
                match = re.search(pattern, text_clean, re.IGNORECASE)
                if match:
                    forest_type = match.group(1).strip().lower()
                    if forest_type in ['reserved', 'आरक्षित']:
                        fra_info['forest_type'] = 'Reserved'
                    elif forest_type in ['protected', 'संरक्षित']:
                        fra_info['forest_type'] = 'Protected'
                    elif forest_type in ['community', 'सामुदायिक']:
                        fra_info['forest_type'] = 'Community'
                    break
            
            # Extract claim type (IFR/CFR)
            claim_type_patterns = [
                r'\\b(IFR|CFR|Individual\\s*Forest\\s*Rights|Community\\s*Forest\\s*Rights)\\b'
            ]
            
            for pattern in claim_type_patterns:
                match = re.search(pattern, text_clean, re.IGNORECASE)
                if match:
                    claim_type = match.group(1).upper()
                    if 'IFR' in claim_type or 'INDIVIDUAL' in claim_type:
                        fra_info['claim_type'] = 'IFR'
                    elif 'CFR' in claim_type or 'COMMUNITY' in claim_type:
                        fra_info['claim_type'] = 'CFR'
                    break
            
            # Extract dates
            date_patterns = [
                r'(?:Submission\\s*Date\\s*:\\s*|Application\\s*Date\\s*:\\s*|दिनांक\\s*:\\s*)(\\d{1,2}[-/]\\d{1,2}[-/]\\d{2,4})',
                r'(?:Approval\\s*Date\\s*:\\s*|स्वीकृति\\s*दिनांक\\s*:\\s*)(\\d{1,2}[-/]\\d{1,2}[-/]\\d{2,4})'
            ]
            
            for pattern in date_patterns:
                match = re.search(pattern, text_clean, re.IGNORECASE)
                if match:
                    date_str = match.group(1)
                    try:
                        # Try different date formats
                        for fmt in ['%d/%m/%Y', '%d-%m-%Y', '%m/%d/%Y', '%m-%d-%Y']:
                            try:
                                parsed_date = datetime.strptime(date_str, fmt)
                                if 'submission' in pattern.lower() or 'application' in pattern.lower():
                                    fra_info['submission_date'] = parsed_date.isoformat()
                                elif 'approval' in pattern.lower():
                                    fra_info['approval_date'] = parsed_date.isoformat()
                                break
                            except ValueError:
                                continue
                    except Exception as e:
                        logger.warning(f\"Date parsing error: {e}\")
            
            # Remove empty survey numbers
            fra_info['survey_numbers'] = [s for s in fra_info['survey_numbers'] if s]
            
            return fra_info
            
        except Exception as e:
            logger.error(f\"FRA info extraction error: {e}\")
            return {}
    
    def validate_extracted_data(self, extracted_data: Dict[str, Any]) -> Dict[str, Any]:
        \"\"\"
        Validate and clean extracted FRA data.
        
        Args:
            extracted_data: Raw extracted data
            
        Returns:
            Validated data with confidence scores
        \"\"\"
        try:
            validated_data = {}
            confidence_scores = {}
            
            # Validate holder name
            if extracted_data.get('holder_name'):
                name = extracted_data['holder_name'].strip()
                if len(name) >= 3 and re.match(r'^[A-Za-z\\s]+$', name):
                    validated_data['holder_name'] = name
                    confidence_scores['holder_name'] = 0.9
            
            # Validate village
            if extracted_data.get('village'):
                village = extracted_data['village'].strip()
                if len(village) >= 2:
                    validated_data['village'] = village
                    confidence_scores['village'] = 0.8
            
            # Validate district
            if extracted_data.get('district'):
                district = extracted_data['district'].strip()
                if len(district) >= 3:
                    validated_data['district'] = district
                    confidence_scores['district'] = 0.8
            
            # Validate claim number
            if extracted_data.get('claim_number'):
                claim_num = extracted_data['claim_number'].strip()
                if re.match(r'^(FRA[-_]?\\d{4,8}|FR[-_]?\\d{4,8}|\\d{4,8})$', claim_num):
                    validated_data['claim_number'] = claim_num
                    confidence_scores['claim_number'] = 0.95
            
            # Validate area
            if extracted_data.get('area'):
                try:
                    area = float(extracted_data['area'])
                    if 0 < area <= 10000:  # Reasonable area limits
                        validated_data['area'] = area
                        validated_data['area_unit'] = extracted_data.get('area_unit', 'hectares')
                        confidence_scores['area'] = 0.9
                except (ValueError, TypeError):
                    pass
            
            # Validate claim type
            if extracted_data.get('claim_type') in ['IFR', 'CFR']:
                validated_data['claim_type'] = extracted_data['claim_type']
                confidence_scores['claim_type'] = 0.85
            
            # Calculate overall confidence
            if confidence_scores:
                overall_confidence = sum(confidence_scores.values()) / len(confidence_scores)
            else:
                overall_confidence = 0.0
            
            return {
                'validated_data': validated_data,
                'confidence_scores': confidence_scores,
                'overall_confidence': overall_confidence
            }
            
        except Exception as e:
            logger.error(f\"Data validation error: {e}\")
            return {
                'validated_data': {},
                'confidence_scores': {},
                'overall_confidence': 0.0
            }
    
    def process_text(self, text: str) -> Dict[str, Any]:
        \"\"\"
        Complete text processing pipeline for FRA documents.
        
        Args:
            text: Input text from OCR
            
        Returns:
            Complete processing result
        \"\"\"
        try:
            # Extract general entities
            entities = self.extract_entities(text)
            
            # Extract FRA-specific information
            fra_info = self.extract_fra_specific_info(text)
            
            # Validate extracted data
            validation_result = self.validate_extracted_data(fra_info)
            
            return {
                'entities': entities,
                'fra_info': fra_info,
                'validated_data': validation_result['validated_data'],
                'confidence_scores': validation_result['confidence_scores'],
                'overall_confidence': validation_result['overall_confidence'],
                'raw_text': text
            }
            
        except Exception as e:
            logger.error(f\"Text processing error: {e}\")
            return {
                'entities': {},
                'fra_info': {},
                'validated_data': {},
                'confidence_scores': {},
                'overall_confidence': 0.0,
                'raw_text': text,
                'error': str(e)
            }


# Global NER service instance
ner_service = NERService()"