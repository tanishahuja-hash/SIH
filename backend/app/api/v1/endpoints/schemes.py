from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer
from pydantic import BaseModel, UUID4
from typing import List, Optional
from sqlalchemy.orm import Session
import logging

from app.core.database import get_db
from app.core.security import get_current_user, require_read, require_admin
from app.models.user import User
from app.models.government_scheme import GovernmentScheme
from app.models.scheme_eligibility import SchemeEligibility
from app.models.fra_claim import FRAClaim

logger = logging.getLogger(__name__)
router = APIRouter()
security = HTTPBearer()


class SchemeResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    scheme_type: Optional[str]
    ministry: Optional[str]
    eligibility_criteria: Optional[dict]
    benefits: Optional[dict]
    is_active: bool
    created_at: str

    class Config:
        from_attributes = True


class SchemeEligibilityResponse(BaseModel):
    id: str
    fra_claim_id: str
    scheme_id: str
    scheme_name: Optional[str]
    eligibility_score: float
    eligibility_percentage: float
    priority_score: Optional[float]
    priority_level: str
    status: str
    is_eligible: bool
    recommendation_date: str
    recommendation_reasons: Optional[dict]
    created_at: str

    class Config:
        from_attributes = True


class ConvergenceRequest(BaseModel):
    fra_claim_id: UUID4
    force_recalculate: bool = False


@router.get("/", response_model=List[SchemeResponse])
async def get_government_schemes(
    skip: int = 0,
    limit: int = 20,
    scheme_type: Optional[str] = None,
    is_active: Optional[bool] = True,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Get list of government schemes."""
    logger.info(f"Get government schemes requested by user: {current_user.username}")
    
    query = db.query(GovernmentScheme)
    
    # Apply filters
    if scheme_type:
        query = query.filter(GovernmentScheme.scheme_type == scheme_type)
    
    if is_active is not None:
        query = query.filter(GovernmentScheme.is_active == is_active)
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    schemes = query.offset(skip).limit(limit).all()
    
    # Convert to response format
    response_schemes = []
    for scheme in schemes:
        response_schemes.append(SchemeResponse(
            id=str(scheme.id),
            name=scheme.name,
            description=scheme.description,
            scheme_type=scheme.scheme_type,
            ministry=scheme.ministry,
            eligibility_criteria=scheme.eligibility_criteria,
            benefits=scheme.benefits,
            is_active=scheme.is_active,
            created_at=scheme.created_at.isoformat()
        ))
    
    return response_schemes


@router.get("/{scheme_id}", response_model=SchemeResponse)
async def get_scheme(
    scheme_id: str,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Get a specific government scheme by ID."""
    logger.info(f"Get scheme {scheme_id} requested by user: {current_user.username}")
    
    scheme = db.query(GovernmentScheme).filter(GovernmentScheme.id == scheme_id).first()
    
    if not scheme:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Government scheme not found"
        )
    
    return SchemeResponse(
        id=str(scheme.id),
        name=scheme.name,
        description=scheme.description,
        scheme_type=scheme.scheme_type,
        ministry=scheme.ministry,
        eligibility_criteria=scheme.eligibility_criteria,
        benefits=scheme.benefits,
        is_active=scheme.is_active,
        created_at=scheme.created_at.isoformat()
    )


@router.post("/convergence")
async def calculate_scheme_convergence(
    request: ConvergenceRequest,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Calculate scheme convergence for a FRA claim."""
    logger.info(f"Scheme convergence calculation for claim {request.fra_claim_id} by user: {current_user.username}")
    
    # Get FRA claim
    fra_claim = db.query(FRAClaim).filter(FRAClaim.id == request.fra_claim_id).first()
    if not fra_claim:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="FRA claim not found"
        )
    
    # Get active schemes
    active_schemes = db.query(GovernmentScheme).filter(GovernmentScheme.is_active == True).all()
    
    convergence_results = []
    
    for scheme in active_schemes:
        # Check if eligibility already exists
        existing_eligibility = db.query(SchemeEligibility).filter(
            SchemeEligibility.fra_claim_id == request.fra_claim_id,
            SchemeEligibility.scheme_id == scheme.id
        ).first()
        
        if existing_eligibility and not request.force_recalculate:
            # Use existing calculation
            eligibility_dict = existing_eligibility.to_dict()
            convergence_results.append(SchemeEligibilityResponse(**eligibility_dict))
        else:
            # Calculate new eligibility
            # Prepare claim data for eligibility check
            claim_data = {
                "holder_name": fra_claim.holder_name,
                "claim_type": fra_claim.claim_type,
                "area_hectares": float(fra_claim.area_hectares),
                "status": fra_claim.status,
                "village_id": str(fra_claim.village_id),
                "tribal_population_percentage": fra_claim.village.tribal_percentage if fra_claim.village else 0,
                "processing_duration_days": fra_claim.processing_duration_days
            }
            
            # Calculate eligibility score
            eligibility_score = scheme.check_eligibility(claim_data)
            
            if existing_eligibility:
                # Update existing
                existing_eligibility.eligibility_score = eligibility_score
                existing_eligibility.calculate_priority_score(claim_data)
                db.commit()
                db.refresh(existing_eligibility)
                
                eligibility_dict = existing_eligibility.to_dict()
                convergence_results.append(SchemeEligibilityResponse(**eligibility_dict))
            else:
                # Create new eligibility record
                new_eligibility = SchemeEligibility(
                    fra_claim_id=request.fra_claim_id,
                    scheme_id=scheme.id,
                    eligibility_score=eligibility_score
                )
                
                # Calculate priority score
                new_eligibility.calculate_priority_score(claim_data)
                
                # Add recommendation reasons
                if eligibility_score >= 0.7:
                    new_eligibility.add_recommendation_reason(
                        f"High eligibility score ({eligibility_score:.2f}) for {scheme.name}",
                        eligibility_score
                    )
                
                db.add(new_eligibility)
                db.commit()
                db.refresh(new_eligibility)
                
                eligibility_dict = new_eligibility.to_dict()
                convergence_results.append(SchemeEligibilityResponse(**eligibility_dict))
    
    logger.info(f"Calculated convergence for {len(convergence_results)} schemes")
    
    return {
        "fra_claim_id": str(request.fra_claim_id),
        "total_schemes_evaluated": len(active_schemes),
        "eligible_schemes": len([r for r in convergence_results if r.is_eligible]),
        "convergence_results": convergence_results
    }


@router.get("/eligibility/fra-claim/{fra_claim_id}")
async def get_claim_scheme_eligibility(
    fra_claim_id: str,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Get scheme eligibility for a specific FRA claim."""
    logger.info(f"Get scheme eligibility for claim {fra_claim_id} by user: {current_user.username}")
    
    # Check if FRA claim exists
    fra_claim = db.query(FRAClaim).filter(FRAClaim.id == fra_claim_id).first()
    if not fra_claim:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="FRA claim not found"
        )
    
    # Get eligibility records
    eligibilities = db.query(SchemeEligibility).filter(
        SchemeEligibility.fra_claim_id == fra_claim_id
    ).all()
    
    response_eligibilities = []
    for eligibility in eligibilities:
        eligibility_dict = eligibility.to_dict()
        response_eligibilities.append(SchemeEligibilityResponse(**eligibility_dict))
    
    return {
        "fra_claim_id": fra_claim_id,
        "total_eligibilities": len(response_eligibilities),
        "eligible_schemes": len([e for e in response_eligibilities if e.is_eligible]),
        "eligibilities": response_eligibilities
    }


@router.get("/statistics/convergence")
async def get_convergence_statistics(
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Get overall scheme convergence statistics."""
    logger.info(f"Get convergence statistics by user: {current_user.username}")
    
    total_claims = db.query(FRAClaim).count()
    total_schemes = db.query(GovernmentScheme).filter(GovernmentScheme.is_active == True).count()
    total_eligibilities = db.query(SchemeEligibility).count()
    eligible_count = db.query(SchemeEligibility).filter(SchemeEligibility.eligibility_score >= 0.7).count()
    
    # Get scheme-wise statistics
    scheme_stats = {}
    schemes = db.query(GovernmentScheme).filter(GovernmentScheme.is_active == True).all()
    
    for scheme in schemes:
        scheme_eligibilities = db.query(SchemeEligibility).filter(
            SchemeEligibility.scheme_id == scheme.id
        ).count()
        scheme_eligible = db.query(SchemeEligibility).filter(
            SchemeEligibility.scheme_id == scheme.id,
            SchemeEligibility.eligibility_score >= 0.7
        ).count()
        
        scheme_stats[scheme.name] = {
            "total_evaluations": scheme_eligibilities,
            "eligible_claims": scheme_eligible,
            "eligibility_rate": scheme_eligible / scheme_eligibilities * 100 if scheme_eligibilities > 0 else 0
        }
    
    return {
        "total_fra_claims": total_claims,
        "total_active_schemes": total_schemes,
        "total_eligibility_evaluations": total_eligibilities,
        "total_eligible_evaluations": eligible_count,
        "overall_eligibility_rate": eligible_count / total_eligibilities * 100 if total_eligibilities > 0 else 0,
        "scheme_wise_statistics": scheme_stats
    }