from sqlalchemy import Column, String, Integer, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from sqlalchemy import DateTime
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from app.core.database import Base
import uuid


class State(Base):
    """State administrative boundary model."""
    
    __tablename__ = "states"
    __table_args__ = {'schema': 'fra_atlas'}
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    code = Column(String(10), unique=True, nullable=False, index=True)
    geometry = Column(Geometry('MULTIPOLYGON', srid=4326))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    districts = relationship("District", back_populates="state", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<State(id={self.id}, name={self.name}, code={self.code})>"


class District(Base):
    """District administrative boundary model."""
    
    __tablename__ = "districts"
    __table_args__ = {'schema': 'fra_atlas'}
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    state_id = Column(UUID(as_uuid=True), ForeignKey("fra_atlas.states.id"), nullable=False)
    name = Column(String(255), nullable=False)
    code = Column(String(10), nullable=False)
    geometry = Column(Geometry('MULTIPOLYGON', srid=4326))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    state = relationship("State", back_populates="districts")
    villages = relationship("Village", back_populates="district", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<District(id={self.id}, name={self.name}, state={self.state.name if self.state else None})>"


class Village(Base):
    """Village administrative boundary model."""
    
    __tablename__ = "villages"
    __table_args__ = {'schema': 'fra_atlas'}
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    district_id = Column(UUID(as_uuid=True), ForeignKey("fra_atlas.districts.id"), nullable=False)
    name = Column(String(255), nullable=False)
    code = Column(String(20))
    population = Column(Integer)
    tribal_population = Column(Integer)
    geometry = Column(Geometry('MULTIPOLYGON', srid=4326))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    district = relationship("District", back_populates="villages")
    fra_claims = relationship("FRAClaim", back_populates="village", cascade="all, delete-orphan")
    detected_assets = relationship("DetectedAsset", back_populates="village", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Village(id={self.id}, name={self.name}, district={self.district.name if self.district else None})>"
    
    @property
    def tribal_percentage(self):
        """Calculate percentage of tribal population."""
        if self.population and self.tribal_population:
            return (self.tribal_population / self.population) * 100
        return 0.0
    
    @property
    def full_name(self):
        """Get village full name with district and state."""
        parts = [self.name]
        if self.district:
            parts.append(self.district.name)
            if self.district.state:
                parts.append(self.district.state.name)
        return ", ".join(parts)