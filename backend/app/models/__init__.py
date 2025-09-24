# Import all models to ensure they are registered with SQLAlchemy
from .user import User
from .administrative import State, District, Village
from .government_scheme import GovernmentScheme
from .fra_claim import FRAClaim
from .detected_asset import DetectedAsset
from .scheme_eligibility import SchemeEligibility
from .document_processing_job import DocumentProcessingJob

__all__ = [
    "User",
    "State",
    "District", 
    "Village",
    "GovernmentScheme",
    "FRAClaim",
    "DetectedAsset",
    "SchemeEligibility",
    "DocumentProcessingJob"
]