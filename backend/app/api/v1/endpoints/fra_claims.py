from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer
from pydantic import BaseModel, UUID4
from typing import List, Optional
from sqlalchemy.orm import Session
import logging

from app.core.database import get_db
from app.core.security import get_current_user, require_read, require_write
from app.models.user import User
from app.models.fra_claim import FRAClaim
from app.models.administrative import Village

logger = logging.getLogger(__name__)
router = APIRouter()
security = HTTPBearer()


class FRAClaimCreate(BaseModel):
    claim_number: str
    holder_name: str
    village_id: UUID4
    claim_type: str
    area_hectares: float
    submission_date: Optional[str] = None


class FRAClaimUpdate(BaseModel):
    holder_name: Optional[str] = None
    area_hectares: Optional[float] = None
    status: Optional[str] = None
    rejection_reason: Optional[str] = None


class FRAClaimResponse(BaseModel):
    id: str
    claim_number: str
    holder_name: str
    village_id: str
    village_name: Optional[str]
    claim_type: str
    area_hectares: float
    area_acres: float
    status: str
    submission_date: Optional[str]
    approval_date: Optional[str]
    rejection_reason: Optional[str]
    document_count: int
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


@router.get("/", response_model=List[FRAClaimResponse])
async def get_fra_claims(
    skip: int = 0,
    limit: int = 20,
    status_filter: Optional[str] = None,
    village_id: Optional[str] = None,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Get list of FRA claims with pagination and filtering."""
    logger.info(f"Get FRA claims requested by user: {current_user.username}")
    
    query = db.query(FRAClaim)
    
    # Apply filters
    if status_filter:
        query = query.filter(FRAClaim.status == status_filter)
    
    if village_id:
        query = query.filter(FRAClaim.village_id == village_id)
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    claims = query.offset(skip).limit(limit).all()
    
    # Convert to response format
    response_claims = []
    for claim in claims:
        claim_dict = claim.to_dict()
        response_claims.append(FRAClaimResponse(**claim_dict))
    
    return response_claims


@router.post("/", response_model=FRAClaimResponse)
async def create_fra_claim(
    claim_data: FRAClaimCreate,
    current_user: User = Depends(require_write),
    db: Session = Depends(get_db)
):
    """Create a new FRA claim."""
    logger.info(f"Create FRA claim requested by user: {current_user.username}")
    
    # Check if village exists
    village = db.query(Village).filter(Village.id == claim_data.village_id).first()
    if not village:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Village not found"
        )
    
    # Check if claim number already exists
    existing_claim = db.query(FRAClaim).filter(
        FRAClaim.claim_number == claim_data.claim_number
    ).first()
    if existing_claim:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Claim number already exists"
        )
    
    # Create new claim
    new_claim = FRAClaim(
        claim_number=claim_data.claim_number,
        holder_name=claim_data.holder_name,
        village_id=claim_data.village_id,
        claim_type=claim_data.claim_type,
        area_hectares=claim_data.area_hectares,
        submission_date=claim_data.submission_date
    )
    
    db.add(new_claim)
    db.commit()
    db.refresh(new_claim)
    
    logger.info(f"FRA claim created: {new_claim.claim_number}")
    
    claim_dict = new_claim.to_dict()
    return FRAClaimResponse(**claim_dict)


@router.get("/{claim_id}", response_model=FRAClaimResponse)
async def get_fra_claim(
    claim_id: str,
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Get a specific FRA claim by ID."""
    logger.info(f"Get FRA claim {claim_id} requested by user: {current_user.username}")
    
    claim = db.query(FRAClaim).filter(FRAClaim.id == claim_id).first()
    
    if not claim:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="FRA claim not found"
        )
    
    claim_dict = claim.to_dict()
    return FRAClaimResponse(**claim_dict)


@router.put("/{claim_id}", response_model=FRAClaimResponse)
async def update_fra_claim(
    claim_id: str,
    claim_update: FRAClaimUpdate,
    current_user: User = Depends(require_write),
    db: Session = Depends(get_db)
):
    """Update a FRA claim."""
    logger.info(f"Update FRA claim {claim_id} requested by user: {current_user.username}")
    
    claim = db.query(FRAClaim).filter(FRAClaim.id == claim_id).first()
    
    if not claim:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="FRA claim not found"
        )
    
    # Update fields
    update_data = claim_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(claim, field, value)
    
    db.commit()
    db.refresh(claim)
    
    logger.info(f"FRA claim updated: {claim.claim_number}")
    
    claim_dict = claim.to_dict()
    return FRAClaimResponse(**claim_dict)


@router.delete("/{claim_id}")
async def delete_fra_claim(
    claim_id: str,
    current_user: User = Depends(require_write),
    db: Session = Depends(get_db)
):
    """Delete a FRA claim."""
    logger.info(f"Delete FRA claim {claim_id} requested by user: {current_user.username}")
    
    claim = db.query(FRAClaim).filter(FRAClaim.id == claim_id).first()
    
    if not claim:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="FRA claim not found"
        )
    
    db.delete(claim)
    db.commit()
    
    logger.info(f"FRA claim deleted: {claim.claim_number}")
    
    return {"message": "FRA claim deleted successfully"}


@router.get("/statistics/summary")
async def get_fra_claims_statistics(
    current_user: User = Depends(require_read),
    db: Session = Depends(get_db)
):
    """Get FRA claims statistics summary."""
    logger.info(f"Get FRA claims statistics requested by user: {current_user.username}")
    
    total_claims = db.query(FRAClaim).count()
    approved_claims = db.query(FRAClaim).filter(FRAClaim.status == "APPROVED").count()
    pending_claims = db.query(FRAClaim).filter(FRAClaim.status == "PENDING").count()
    rejected_claims = db.query(FRAClaim).filter(FRAClaim.status == "REJECTED").count()
    
    # Calculate total area
    total_area_result = db.query(FRAClaim.area_hectares).filter(
        FRAClaim.status == "APPROVED"
    ).all()
    total_area = sum(float(area[0]) for area in total_area_result if area[0])
    
    return {
        "total_claims": total_claims,
        "approved_claims": approved_claims,
        "pending_claims": pending_claims,
        "rejected_claims": rejected_claims,
        "approval_rate": approved_claims / total_claims * 100 if total_claims > 0 else 0,
        "total_approved_area_hectares": total_area,
        "total_approved_area_acres": total_area * 2.47105,
        "average_claim_size_hectares": total_area / approved_claims if approved_claims > 0 else 0
    }