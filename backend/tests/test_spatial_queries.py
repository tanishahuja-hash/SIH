"""
Tests for spatial query service and WebGIS functionality.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from sqlalchemy.orm import Session
from geoalchemy2 import Geometry
from shapely.geometry import Point, Polygon
from shapely import wkt

from app.services.spatial_query_service import SpatialQueryService
from app.models.fra_claim import FRAClaim
from app.models.asset_detection import AssetDetection
from app.core.database import get_db


class TestSpatialQueryService:
    """Test spatial query service functionality."""
    
    @pytest.fixture
    def spatial_service(self, db_session):
        """Create spatial query service instance."""
        return SpatialQueryService(db_session)
    
    @pytest.fixture
    def sample_geometry(self):
        """Create sample geometry for testing."""
        return "POLYGON((77.0 28.0, 77.1 28.0, 77.1 28.1, 77.0 28.1, 77.0 28.0))"
    
    @pytest.fixture
    def sample_point(self):
        """Create sample point for testing."""
        return "POINT(77.05 28.05)"
    
    def test_find_intersecting_claims(self, spatial_service, db_session, sample_geometry):
        """Test finding FRA claims that intersect with given geometry."""
        # Create mock FRA claims
        claim1 = FRAClaim(
            claim_number="FRA001",
            holder_name="Test Holder 1",
            geometry=sample_geometry,
            status="approved"
        )
        claim2 = FRAClaim(
            claim_number="FRA002", 
            holder_name="Test Holder 2",
            geometry="POLYGON((77.2 28.2, 77.3 28.2, 77.3 28.3, 77.2 28.3, 77.2 28.2))",
            status="approved"
        )
        
        db_session.add_all([claim1, claim2])
        db_session.commit()
        
        # Test intersection query
        query_geom = "POLYGON((77.0 28.0, 77.15 28.0, 77.15 28.15, 77.0 28.15, 77.0 28.0))"
        result = spatial_service.find_intersecting_claims(query_geom)
        
        assert len(result) == 1
        assert result[0].claim_number == "FRA001"
    
    def test_find_claims_within_distance(self, spatial_service, db_session, sample_point):
        """Test finding FRA claims within distance of a point."""
        # Create mock FRA claims
        claim1 = FRAClaim(
            claim_number="FRA001",
            holder_name="Test Holder 1", 
            geometry="POLYGON((77.0 28.0, 77.1 28.0, 77.1 28.1, 77.0 28.1, 77.0 28.0))",
            status="approved"
        )
        claim2 = FRAClaim(
            claim_number="FRA002",
            holder_name="Test Holder 2",
            geometry="POLYGON((78.0 29.0, 78.1 29.0, 78.1 29.1, 78.0 29.1, 78.0 29.0))",
            status="approved"
        )
        
        db_session.add_all([claim1, claim2])
        db_session.commit()
        
        # Test distance query (1000 meters)
        result = spatial_service.find_claims_within_distance(sample_point, 1000)
        
        assert len(result) == 1
        assert result[0].claim_number == "FRA001"
    
    def test_calculate_area(self, spatial_service, sample_geometry):
        """Test area calculation for geometry."""
        area = spatial_service.calculate_area(sample_geometry)
        assert area > 0
        assert isinstance(area, float)
    
    def test_calculate_buffer(self, spatial_service, sample_point):
        """Test buffer calculation around geometry."""
        buffer_geom = spatial_service.calculate_buffer(sample_point, 100)
        assert buffer_geom is not None
        assert "POLYGON" in buffer_geom
    
    def test_get_administrative_boundaries(self, spatial_service, db_session, sample_point):
        """Test retrieving administrative boundaries for a point."""
        # Mock administrative boundary data
        with patch.object(spatial_service, '_query_administrative_boundaries') as mock_query:
            mock_query.return_value = {
                'state': 'Delhi',
                'district': 'New Delhi',
                'block': 'Central Delhi',
                'village': 'Connaught Place'
            }
            
            boundaries = spatial_service.get_administrative_boundaries(sample_point)
            
            assert boundaries['state'] == 'Delhi'
            assert boundaries['district'] == 'New Delhi'
            assert boundaries['block'] == 'Central Delhi'
            assert boundaries['village'] == 'Connaught Place'
    
    def test_validate_geometry(self, spatial_service):
        """Test geometry validation."""
        # Valid geometry
        valid_geom = "POLYGON((77.0 28.0, 77.1 28.0, 77.1 28.1, 77.0 28.1, 77.0 28.0))"
        assert spatial_service.validate_geometry(valid_geom) is True
        
        # Invalid geometry
        invalid_geom = "POLYGON((77.0 28.0, 77.1 28.0))"  # Not enough points
        assert spatial_service.validate_geometry(invalid_geom) is False
        
        # Malformed geometry
        malformed_geom = "INVALID_GEOMETRY"
        assert spatial_service.validate_geometry(malformed_geom) is False
    
    def test_convert_coordinates(self, spatial_service):
        """Test coordinate system conversion."""
        # Test WGS84 to UTM conversion
        lng, lat = 77.0, 28.0
        utm_x, utm_y = spatial_service.convert_coordinates(lng, lat, 'EPSG:4326', 'EPSG:32643')
        
        assert utm_x is not None
        assert utm_y is not None
        assert isinstance(utm_x, float)
        assert isinstance(utm_y, float)
    
    def test_get_elevation_data(self, spatial_service, sample_point):
        """Test elevation data retrieval."""
        with patch.object(spatial_service, '_query_elevation_service') as mock_elevation:
            mock_elevation.return_value = 250.5
            
            elevation = spatial_service.get_elevation_data(sample_point)
            
            assert elevation == 250.5
            assert isinstance(elevation, float)
    
    def test_spatial_statistics(self, spatial_service, db_session):
        """Test spatial statistics calculation."""
        # Create mock data
        claim1 = FRAClaim(
            claim_number="FRA001",
            holder_name="Test Holder 1",
            geometry="POLYGON((77.0 28.0, 77.1 28.0, 77.1 28.1, 77.0 28.1, 77.0 28.0))",
            status="approved",
            area_hectares=10.5
        )
        claim2 = FRAClaim(
            claim_number="FRA002",
            holder_name="Test Holder 2", 
            geometry="POLYGON((77.2 28.2, 77.3 28.2, 77.3 28.3, 77.2 28.3, 77.2 28.2))",
            status="pending",
            area_hectares=8.2
        )
        
        db_session.add_all([claim1, claim2])
        db_session.commit()
        
        stats = spatial_service.get_spatial_statistics()
        
        assert 'total_claims' in stats
        assert 'total_area' in stats
        assert 'status_distribution' in stats
        assert stats['total_claims'] >= 2
        assert stats['total_area'] > 0


class TestWebGISAPI:
    """Test WebGIS API endpoints."""
    
    def test_get_map_layers(self, client, auth_headers):
        """Test retrieving available map layers."""
        response = client.get("/api/webgis/layers", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert 'layers' in data
        assert isinstance(data['layers'], list)
    
    def test_spatial_query_endpoint(self, client, auth_headers):
        """Test spatial query API endpoint."""
        query_data = {
            "geometry": "POLYGON((77.0 28.0, 77.1 28.0, 77.1 28.1, 77.0 28.1, 77.0 28.0))",
            "query_type": "intersects",
            "layer": "fra_claims"
        }
        
        response = client.post("/api/webgis/spatial-query", 
                             json=query_data, 
                             headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert 'features' in data
        assert isinstance(data['features'], list)
    
    def test_get_tile_endpoint(self, client, auth_headers):
        """Test map tile serving endpoint."""
        response = client.get("/api/webgis/tiles/fra_claims/10/500/300.png", 
                            headers=auth_headers)
        
        # Should return tile image or 404 if not found
        assert response.status_code in [200, 404]
        
        if response.status_code == 200:
            assert response.headers["content-type"].startswith("image/")
    
    def test_buffer_analysis_endpoint(self, client, auth_headers):
        """Test buffer analysis API endpoint."""
        buffer_data = {
            "geometry": "POINT(77.05 28.05)",
            "distance": 1000,
            "unit": "meters"
        }
        
        response = client.post("/api/webgis/buffer-analysis",
                             json=buffer_data,
                             headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert 'buffer_geometry' in data
        assert 'intersecting_features' in data
    
    def test_elevation_profile_endpoint(self, client, auth_headers):
        """Test elevation profile API endpoint."""
        profile_data = {
            "coordinates": [
                [77.0, 28.0],
                [77.1, 28.1]
            ]
        }
        
        response = client.post("/api/webgis/elevation-profile",
                             json=profile_data,
                             headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert 'profile' in data
        assert isinstance(data['profile'], list)
    
    def test_export_data_endpoint(self, client, auth_headers):
        """Test spatial data export endpoint."""
        export_data = {
            "layer": "fra_claims",
            "format": "geojson",
            "bbox": [77.0, 28.0, 77.2, 28.2]
        }
        
        response = client.post("/api/webgis/export",
                             json=export_data,
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        # Check if it's a valid GeoJSON export
        if export_data["format"] == "geojson":
            data = response.json()
            assert 'type' in data
            assert data['type'] == 'FeatureCollection'
            assert 'features' in data


class TestSpatialValidation:
    """Test spatial data validation and processing."""
    
    def test_geometry_simplification(self):
        """Test geometry simplification."""
        from app.utils.spatial_utils import simplify_geometry
        
        complex_geom = "POLYGON((77.0 28.0, 77.01 28.01, 77.02 28.02, 77.1 28.0, 77.1 28.1, 77.0 28.1, 77.0 28.0))"
        simplified = simplify_geometry(complex_geom, tolerance=0.01)
        
        assert simplified is not None
        assert "POLYGON" in simplified
    
    def test_coordinate_validation(self):
        """Test coordinate validation for Indian boundaries."""
        from app.utils.spatial_utils import validate_indian_coordinates
        
        # Valid coordinates within India
        assert validate_indian_coordinates(77.0, 28.0) is True
        
        # Invalid coordinates outside India
        assert validate_indian_coordinates(0.0, 0.0) is False
        assert validate_indian_coordinates(180.0, 90.0) is False
    
    def test_projection_accuracy(self):
        """Test spatial projection accuracy."""
        from app.utils.spatial_utils import calculate_area_accurate
        
        # Test area calculation with proper projection
        geometry = "POLYGON((77.0 28.0, 77.1 28.0, 77.1 28.1, 77.0 28.1, 77.0 28.0))"
        area_hectares = calculate_area_accurate(geometry)
        
        assert area_hectares > 0
        assert isinstance(area_hectares, float)
        # Should be reasonable for a small polygon in India
        assert 100 < area_hectares < 2000  # Between 1-20 sq km seems reasonable


@pytest.mark.integration
class TestSpatialIntegration:
    """Integration tests for spatial functionality."""
    
    def test_end_to_end_spatial_workflow(self, client, auth_headers, db_session):
        """Test complete spatial workflow from data input to query."""
        # 1. Create FRA claim with spatial data
        claim_data = {
            "claim_number": "FRA_SPATIAL_001",
            "holder_name": "Integration Test Holder",
            "village": "Test Village",
            "district": "Test District",
            "state": "Test State",
            "geometry": "POLYGON((77.0 28.0, 77.1 28.0, 77.1 28.1, 77.0 28.1, 77.0 28.0))",
            "area_hectares": 10.5
        }
        
        # Create claim
        response = client.post("/api/fra-claims/", 
                             json=claim_data, 
                             headers=auth_headers)
        assert response.status_code == 201
        claim_id = response.json()["id"]
        
        # 2. Perform spatial query
        query_data = {
            "geometry": "POLYGON((77.05 28.05, 77.15 28.05, 77.15 28.15, 77.05 28.15, 77.05 28.05))",
            "query_type": "intersects",
            "layer": "fra_claims"
        }
        
        response = client.post("/api/webgis/spatial-query",
                             json=query_data,
                             headers=auth_headers)
        assert response.status_code == 200
        
        spatial_results = response.json()
        assert len(spatial_results['features']) >= 1
        
        # Verify the created claim is in results
        found_claim = None
        for feature in spatial_results['features']:
            if feature['properties']['claim_number'] == "FRA_SPATIAL_001":
                found_claim = feature
                break
        
        assert found_claim is not None
        assert found_claim['properties']['holder_name'] == "Integration Test Holder"
        
        # 3. Test buffer analysis on the claim
        buffer_data = {
            "geometry": f"POINT(77.05 28.05)",
            "distance": 5000,  # 5km buffer
            "unit": "meters"
        }
        
        response = client.post("/api/webgis/buffer-analysis",
                             json=buffer_data,
                             headers=auth_headers)
        assert response.status_code == 200
        
        buffer_results = response.json()
        assert 'buffer_geometry' in buffer_results
        assert 'intersecting_features' in buffer_results