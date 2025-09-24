from sqlalchemy import Column, String, DateTime, Float, ForeignKey, CheckConstraint, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from enum import Enum
from typing import Dict, Any


class EligibilityStatus(str, Enum):
    """Scheme eligibility status."""
    RECOMMENDED = "RECOMMENDED"
    APPLIED = "APPLIED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class SchemeEligibility(Base):
    """Scheme eligibility model for FRA-scheme convergence."""
    
    __tablename__ = "scheme_eligibility"
    __table_args__ = (
        UniqueConstraint('fra_claim_id', 'scheme_id', name='unique_fra_claim_scheme'),
        CheckConstraint("eligibility_score >= 0 AND eligibility_score <= 1", name="check_eligibility_score"),
        CheckConstraint("status IN ('RECOMMENDED', 'APPLIED', 'APPROVED', 'REJECTED')", name="check_status"),
        {'schema': 'fra_atlas'}
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    fra_claim_id = Column(UUID(as_uuid=True), ForeignKey("fra_atlas.fra_claims.id"), nullable=False)
    scheme_id = Column(UUID(as_uuid=True), ForeignKey("fra_atlas.government_schemes.id"), nullable=False)
    eligibility_score = Column(Float, nullable=False)
    recommendation_date = Column(DateTime(timezone=True), server_default=func.now())
    status = Column(String(20), nullable=False, default="RECOMMENDED", index=True)
    priority_score = Column(Float)
    recommendation_reasons = Column(JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    fra_claim = relationship("FRAClaim", back_populates="scheme_eligibilities")
    scheme = relationship("GovernmentScheme", back_populates="eligibilities")
    
    def __repr__(self):
        return f"<SchemeEligibility(fra_claim={self.fra_claim_id}, scheme={self.scheme_id}, score={self.eligibility_score}, status={self.status})>"
    
    @property
    def is_eligible(self) -> bool:
        """Check if eligibility score meets minimum threshold."""
        return self.eligibility_score >= 0.7
    
    @property
    def eligibility_percentage(self) -> float:
        """Get eligibility score as percentage."""
        return self.eligibility_score * 100
    
    @property
    def priority_level(self) -> str:
        """Get priority level based on priority score."""
        if not self.priority_score:
            return "Not Calculated"
        
        if self.priority_score >= 0.8:
            return "High"
        elif self.priority_score >= 0.6:
            return "Medium"
        else:
            return "Low"
    
    def calculate_priority_score(self, claim_data: Dict[str, Any]) -> float:
        """
        Calculate priority score based on various factors.
        
        Args:
            claim_data: Dictionary containing claim and village information
            
        Returns:
            Priority score between 0 and 1
        """
        priority_factors = {
            'tribal_population_percentage': 0.3,
            'land_area': 0.2,
            'claim_duration': 0.2,
            'village_development_index': 0.15,
            'scheme_benefit_amount': 0.15
        }
        
        total_score = 0.0
        
        # Factor 1: Tribal population percentage
        tribal_percentage = claim_data.get('tribal_population_percentage', 0)
        if tribal_percentage > 80:
            total_score += priority_factors['tribal_population_percentage'] * 1.0
        elif tribal_percentage > 60:
            total_score += priority_factors['tribal_population_percentage'] * 0.8
        elif tribal_percentage > 40:
            total_score += priority_factors['tribal_population_percentage'] * 0.6
        else:
            total_score += priority_factors['tribal_population_percentage'] * 0.4
        
        # Factor 2: Land area (larger claims get higher priority)
        land_area = claim_data.get('area_hectares', 0)
        if land_area > 5:
            total_score += priority_factors['land_area'] * 1.0
        elif land_area > 2:
            total_score += priority_factors['land_area'] * 0.8
        elif land_area > 1:
            total_score += priority_factors['land_area'] * 0.6
        else:
            total_score += priority_factors['land_area'] * 0.4
        
        # Factor 3: Claim duration (older claims get higher priority)
        claim_duration = claim_data.get('processing_duration_days', 0)
        if claim_duration > 365:
            total_score += priority_factors['claim_duration'] * 1.0
        elif claim_duration > 180:
            total_score += priority_factors['claim_duration'] * 0.8
        elif claim_duration > 90:
            total_score += priority_factors['claim_duration'] * 0.6
        else:
            total_score += priority_factors['claim_duration'] * 0.4
        
        # Factor 4: Village development index (lower development = higher priority)
        dev_index = claim_data.get('village_development_index', 0.5)
        if dev_index < 0.3:
            total_score += priority_factors['village_development_index'] * 1.0
        elif dev_index < 0.5:
            total_score += priority_factors['village_development_index'] * 0.8
        elif dev_index < 0.7:
            total_score += priority_factors['village_development_index'] * 0.6
        else:
            total_score += priority_factors['village_development_index'] * 0.4
        
        # Factor 5: Scheme benefit amount (higher benefits = higher priority)
        benefit_amount = claim_data.get('scheme_benefit_amount', 0)
        if benefit_amount > 500000:
            total_score += priority_factors['scheme_benefit_amount'] * 1.0
        elif benefit_amount > 200000:
            total_score += priority_factors['scheme_benefit_amount'] * 0.8
        elif benefit_amount > 100000:
            total_score += priority_factors['scheme_benefit_amount'] * 0.6
        else:
            total_score += priority_factors['scheme_benefit_amount'] * 0.4
        
        self.priority_score = min(total_score, 1.0)
        return self.priority_score
    
    def add_recommendation_reason(self, reason: str, score: float = None):
        """Add a recommendation reason."""
        if not self.recommendation_reasons:
            self.recommendation_reasons = {'reasons': []}
        
        reason_data = {
            'reason': reason,
            'timestamp': func.now().isoformat()
        }
        
        if score is not None:
            reason_data['score'] = score
        
        self.recommendation_reasons['reasons'].append(reason_data)
    
    def update_status(self, new_status: str, reason: str = None):
        """Update eligibility status."""
        old_status = self.status
        self.status = new_status
        
        if reason:
            self.add_recommendation_reason(f"Status changed from {old_status} to {new_status}: {reason}")
    
    def to_dict(self) -> dict:
        """Convert eligibility to dictionary for API responses."""
        return {
            'id': str(self.id),
            'fra_claim_id': str(self.fra_claim_id),
            'scheme_id': str(self.scheme_id),
            'scheme_name': self.scheme.name if self.scheme else None,
            'eligibility_score': self.eligibility_score,
            'eligibility_percentage': self.eligibility_percentage,
            'priority_score': self.priority_score,
            'priority_level': self.priority_level,
            'status': self.status,
            'is_eligible': self.is_eligible,
            'recommendation_date': self.recommendation_date.isoformat() if self.recommendation_date else None,
            'recommendation_reasons': self.recommendation_reasons,
            'created_at': self.created_at.isoformat()
        }