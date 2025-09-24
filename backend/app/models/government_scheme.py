from sqlalchemy import Column, String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid


class GovernmentScheme(Base):
    """Government scheme model for welfare scheme integration."""
    
    __tablename__ = "government_schemes"
    __table_args__ = {'schema': 'fra_atlas'}
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    description = Column(Text)
    scheme_type = Column(String(100), index=True)
    eligibility_criteria = Column(JSONB)
    benefits = Column(JSONB)
    ministry = Column(String(255))
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    eligibilities = relationship("SchemeEligibility", back_populates="scheme", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<GovernmentScheme(id={self.id}, name={self.name}, type={self.scheme_type})>"
    
    def check_eligibility(self, fra_claim_data: dict) -> float:
        """
        Check eligibility score for a FRA claim against this scheme.
        
        Args:
            fra_claim_data: Dictionary containing FRA claim information
            
        Returns:
            Eligibility score between 0 and 1
        """
        if not self.eligibility_criteria:
            return 0.0
        
        score = 0.0
        total_criteria = len(self.eligibility_criteria)
        
        for criterion, required_value in self.eligibility_criteria.items():
            claim_value = fra_claim_data.get(criterion)
            
            if claim_value is not None:
                if isinstance(required_value, bool):
                    if claim_value == required_value:
                        score += 1.0
                elif isinstance(required_value, (int, float)):
                    if claim_value >= required_value:
                        score += 1.0
                elif isinstance(required_value, str):
                    if str(claim_value).lower() == required_value.lower():
                        score += 1.0
                elif isinstance(required_value, list):
                    if claim_value in required_value:
                        score += 1.0
        
        return score / total_criteria if total_criteria > 0 else 0.0
    
    def get_benefit_summary(self) -> str:
        """Get a summary of scheme benefits."""
        if not self.benefits:
            return "No benefits information available"
        
        summary_parts = []
        for benefit_type, benefit_value in self.benefits.items():
            if isinstance(benefit_value, (int, float)):
                summary_parts.append(f"{benefit_type}: ₹{benefit_value:,.0f}")
            else:
                summary_parts.append(f"{benefit_type}: {benefit_value}")
        
        return "; ".join(summary_parts)