"""
Tests for asset detection and computer vision functionality.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
import numpy as np
from PIL import Image
import io
import base64

from app.services.asset_detection_service import AssetDetectionService
from app.models.asset_detection import AssetDetection, AssetType
from app.utils.image_processing import ImageProcessor


class TestAssetDetectionService:
    """Test asset detection service functionality."""
    
    @pytest.fixture
    def asset_service(self, db_session):
        """Create asset detection service instance."""
        return AssetDetectionService(db_session)
    
    @pytest.fixture
    def sample_image(self):
        """Create sample image for testing."""
        # Create a simple RGB image
        image = Image.new('RGB', (256, 256), color='green')
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG')
        buffer.seek(0)
        return buffer.getvalue()
    
    @pytest.fixture
    def sample_satellite_data(self):
        """Create sample satellite imagery data."""
        return {
            'image_url': 'https://example.com/satellite/image.tif',
            'coordinates': [77.0, 28.0, 77.1, 28.1],  # bbox
            'resolution': 10,  # meters per pixel
            'capture_date': '2024-01-15',
            'satellite': 'Sentinel-2',
            'cloud_coverage': 5.2
        }
    
    def test_detect_agricultural_assets(self, asset_service, sample_image):
        """Test detection of agricultural assets in satellite imagery."""
        with patch.object(asset_service, '_load_detection_model') as mock_model:
            # Mock model prediction
            mock_predictions = {
                'crops': [
                    {
                        'bbox': [10, 10, 100, 100],
                        'confidence': 0.85,
                        'crop_type': 'rice',
                        'health_score': 0.75
                    },
                    {
                        'bbox': [120, 120, 200, 200],
                        'confidence': 0.92,
                        'crop_type': 'wheat',
                        'health_score': 0.88
                    }
                ],
                'water_bodies': [
                    {
                        'bbox': [50, 150, 150, 200],
                        'confidence': 0.95,
                        'water_type': 'pond'
                    }
                ]
            }
            mock_model.return_value.predict.return_value = mock_predictions
            
            results = asset_service.detect_agricultural_assets(sample_image)
            
            assert 'crops' in results
            assert 'water_bodies' in results
            assert len(results['crops']) == 2
            assert len(results['water_bodies']) == 1
            assert results['crops'][0]['crop_type'] == 'rice'
            assert results['crops'][1]['crop_type'] == 'wheat'
    
    def test_detect_infrastructure_assets(self, asset_service, sample_image):
        """Test detection of infrastructure assets."""
        with patch.object(asset_service, '_load_infrastructure_model') as mock_model:
            mock_predictions = {
                'buildings': [
                    {
                        'bbox': [30, 30, 80, 80],
                        'confidence': 0.88,
                        'building_type': 'residential',
                        'area_sqm': 250
                    }
                ],
                'roads': [
                    {
                        'coordinates': [[0, 50], [256, 50]],
                        'confidence': 0.91,
                        'road_type': 'paved',
                        'width_meters': 6
                    }
                ],
                'boundaries': [
                    {
                        'coordinates': [[0, 0], [256, 0], [256, 256], [0, 256], [0, 0]],
                        'confidence': 0.78,
                        'boundary_type': 'field'
                    }
                ]
            }
            mock_model.return_value.predict.return_value = mock_predictions
            
            results = asset_service.detect_infrastructure_assets(sample_image)
            
            assert 'buildings' in results
            assert 'roads' in results
            assert 'boundaries' in results
            assert len(results['buildings']) == 1
            assert results['buildings'][0]['building_type'] == 'residential'
    
    def test_process_satellite_imagery(self, asset_service, sample_satellite_data):
        """Test processing of satellite imagery for asset detection."""
        with patch.object(asset_service, '_download_satellite_image') as mock_download:
            mock_download.return_value = self.sample_image()
            
            with patch.object(asset_service, 'detect_agricultural_assets') as mock_ag_detect:
                with patch.object(asset_service, 'detect_infrastructure_assets') as mock_infra_detect:
                    mock_ag_detect.return_value = {'crops': [], 'water_bodies': []}
                    mock_infra_detect.return_value = {'buildings': [], 'roads': [], 'boundaries': []}
                    
                    results = asset_service.process_satellite_imagery(sample_satellite_data)
                    
                    assert 'agricultural_assets' in results
                    assert 'infrastructure_assets' in results
                    assert 'metadata' in results
                    assert results['metadata']['satellite'] == 'Sentinel-2'
    
    def test_change_detection_analysis(self, asset_service):
        """Test change detection between two time periods."""
        before_data = {
            'crops': [{'bbox': [10, 10, 100, 100], 'crop_type': 'rice'}],
            'buildings': [{'bbox': [150, 150, 200, 200], 'building_type': 'residential'}]
        }
        
        after_data = {
            'crops': [
                {'bbox': [10, 10, 100, 100], 'crop_type': 'rice'},
                {'bbox': [120, 120, 180, 180], 'crop_type': 'wheat'}
            ],
            'buildings': [
                {'bbox': [150, 150, 200, 200], 'building_type': 'residential'},
                {'bbox': [50, 50, 100, 100], 'building_type': 'commercial'}
            ]
        }
        
        changes = asset_service.detect_changes(before_data, after_data)
        
        assert 'new_assets' in changes
        assert 'removed_assets' in changes
        assert 'modified_assets' in changes
        assert len(changes['new_assets']['crops']) == 1
        assert len(changes['new_assets']['buildings']) == 1
    
    def test_calculate_asset_statistics(self, asset_service, db_session):
        """Test calculation of asset statistics."""
        # Create sample asset detections
        detection1 = AssetDetection(
            claim_id="test-claim-1",
            asset_type=AssetType.CROP,
            asset_subtype="rice",
            geometry="POLYGON((77.0 28.0, 77.05 28.0, 77.05 28.05, 77.0 28.05, 77.0 28.0))",
            confidence_score=0.85,
            area_hectares=2.5,
            detection_date="2024-01-15"
        )
        
        detection2 = AssetDetection(
            claim_id="test-claim-1",
            asset_type=AssetType.BUILDING,
            asset_subtype="residential",
            geometry="POINT(77.025 28.025)",
            confidence_score=0.90,
            area_hectares=0.05,
            detection_date="2024-01-15"
        )
        
        db_session.add_all([detection1, detection2])
        db_session.commit()
        
        stats = asset_service.calculate_statistics("test-claim-1")
        
        assert 'total_assets' in stats
        assert 'asset_distribution' in stats
        assert 'total_area' in stats
        assert stats['total_assets'] == 2
        assert 'CROP' in stats['asset_distribution']
        assert 'BUILDING' in stats['asset_distribution']
    
    def test_validate_detection_results(self, asset_service):
        """Test validation of detection results."""
        valid_results = {
            'crops': [
                {
                    'bbox': [10, 10, 100, 100],
                    'confidence': 0.85,
                    'crop_type': 'rice'
                }
            ],
            'buildings': [
                {
                    'bbox': [150, 150, 200, 200],
                    'confidence': 0.90,
                    'building_type': 'residential'
                }
            ]
        }
        
        assert asset_service.validate_detection_results(valid_results) is True
        
        # Test invalid results (missing required fields)
        invalid_results = {
            'crops': [
                {
                    'bbox': [10, 10, 100, 100],
                    # missing confidence and crop_type
                }
            ]
        }
        
        assert asset_service.validate_detection_results(invalid_results) is False


class TestImageProcessor:
    """Test image processing utilities."""
    
    @pytest.fixture
    def processor(self):
        """Create image processor instance."""
        return ImageProcessor()
    
    @pytest.fixture
    def test_image_array(self):
        """Create test image as numpy array."""
        return np.random.randint(0, 255, (256, 256, 3), dtype=np.uint8)
    
    def test_preprocess_satellite_image(self, processor, test_image_array):
        """Test satellite image preprocessing."""
        processed = processor.preprocess_satellite_image(test_image_array)
        
        assert processed is not None
        assert processed.shape == test_image_array.shape
        assert processed.dtype == np.float32
        assert 0 <= processed.min() <= 1
        assert 0 <= processed.max() <= 1
    
    def test_normalize_image(self, processor, test_image_array):
        """Test image normalization."""
        normalized = processor.normalize_image(test_image_array)
        
        assert normalized.shape == test_image_array.shape
        assert normalized.dtype == np.float32
        assert np.allclose(normalized.mean(), 0, atol=0.1)
        assert np.allclose(normalized.std(), 1, atol=0.1)
    
    def test_apply_cloud_mask(self, processor, test_image_array):
        """Test cloud masking functionality."""
        # Create mock cloud mask
        cloud_mask = np.random.choice([0, 1], size=(256, 256), p=[0.9, 0.1])
        
        masked_image = processor.apply_cloud_mask(test_image_array, cloud_mask)
        
        assert masked_image.shape == test_image_array.shape
        # Verify that cloudy pixels are masked (set to 0)
        cloudy_pixels = cloud_mask == 1
        assert np.all(masked_image[cloudy_pixels] == 0)
    
    def test_enhance_image_contrast(self, processor, test_image_array):
        """Test image contrast enhancement."""
        enhanced = processor.enhance_contrast(test_image_array)
        
        assert enhanced.shape == test_image_array.shape
        assert enhanced.dtype == test_image_array.dtype
        # Enhanced image should have better contrast
        original_range = test_image_array.max() - test_image_array.min()
        enhanced_range = enhanced.max() - enhanced.min()
        assert enhanced_range >= original_range
    
    def test_extract_vegetation_indices(self, processor):
        """Test vegetation index calculation."""
        # Create mock multispectral data (NIR, Red, Green, Blue)
        nir_band = np.random.randint(100, 255, (256, 256), dtype=np.uint8)
        red_band = np.random.randint(50, 150, (256, 256), dtype=np.uint8)
        green_band = np.random.randint(60, 180, (256, 256), dtype=np.uint8)
        blue_band = np.random.randint(40, 120, (256, 256), dtype=np.uint8)
        
        multispectral = np.stack([nir_band, red_band, green_band, blue_band], axis=-1)
        
        indices = processor.calculate_vegetation_indices(multispectral)
        
        assert 'ndvi' in indices
        assert 'evi' in indices
        assert 'savi' in indices
        
        # NDVI should be between -1 and 1
        assert -1 <= indices['ndvi'].min() <= 1
        assert -1 <= indices['ndvi'].max() <= 1
    
    def test_segment_image(self, processor, test_image_array):
        """Test image segmentation."""
        segments = processor.segment_image(test_image_array, n_segments=100)
        
        assert segments.shape == test_image_array.shape[:2]  # 2D segmentation map
        assert segments.dtype == np.int32
        assert segments.min() >= 0
        assert segments.max() < 100


class TestAssetDetectionAPI:
    """Test asset detection API endpoints."""
    
    def test_upload_satellite_image(self, client, auth_headers):
        """Test satellite image upload endpoint."""
        # Create mock image file
        image = Image.new('RGB', (256, 256), color='green')
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG')
        buffer.seek(0)
        
        files = {'file': ('test_image.jpg', buffer, 'image/jpeg')}
        data = {
            'coordinates': '[77.0, 28.0, 77.1, 28.1]',
            'resolution': '10',
            'capture_date': '2024-01-15'
        }
        
        response = client.post("/api/asset-detection/upload-image",
                             files=files,
                             data=data,
                             headers=auth_headers)
        
        assert response.status_code == 201
        result = response.json()
        assert 'image_id' in result
        assert 'processing_status' in result
    
    def test_process_detection_request(self, client, auth_headers):
        """Test asset detection processing request."""
        detection_request = {
            'image_id': 'test-image-id',
            'detection_types': ['agricultural', 'infrastructure'],
            'confidence_threshold': 0.8,
            'claim_id': 'test-claim-id'
        }
        
        with patch('app.services.asset_detection_service.AssetDetectionService.process_satellite_imagery') as mock_process:
            mock_process.return_value = {
                'agricultural_assets': {'crops': [], 'water_bodies': []},
                'infrastructure_assets': {'buildings': [], 'roads': []},
                'processing_time': 45.2
            }
            
            response = client.post("/api/asset-detection/process",
                                 json=detection_request,
                                 headers=auth_headers)
            
            assert response.status_code == 202  # Accepted for processing
            result = response.json()
            assert 'task_id' in result
            assert 'status' in result
    
    def test_get_detection_results(self, client, auth_headers):
        """Test retrieving detection results."""
        response = client.get("/api/asset-detection/results/test-task-id",
                            headers=auth_headers)
        
        # Should return results or status
        assert response.status_code in [200, 202, 404]
        
        if response.status_code == 200:
            result = response.json()
            assert 'status' in result
            assert 'results' in result
    
    def test_get_claim_assets(self, client, auth_headers, db_session):
        """Test retrieving assets for a specific claim."""
        # Create sample asset detection
        detection = AssetDetection(
            claim_id="test-claim-id",
            asset_type=AssetType.CROP,
            asset_subtype="rice",
            geometry="POLYGON((77.0 28.0, 77.05 28.0, 77.05 28.05, 77.0 28.05, 77.0 28.0))",
            confidence_score=0.85,
            area_hectares=2.5
        )
        
        db_session.add(detection)
        db_session.commit()
        
        response = client.get("/api/asset-detection/claims/test-claim-id/assets",
                            headers=auth_headers)
        
        assert response.status_code == 200
        result = response.json()
        assert 'assets' in result
        assert 'statistics' in result
        assert len(result['assets']) >= 1
    
    def test_compare_time_periods(self, client, auth_headers):
        """Test time-series comparison API."""
        comparison_request = {
            'claim_id': 'test-claim-id',
            'before_date': '2023-01-15',
            'after_date': '2024-01-15',
            'analysis_type': 'change_detection'
        }
        
        with patch('app.services.asset_detection_service.AssetDetectionService.detect_changes') as mock_changes:
            mock_changes.return_value = {
                'new_assets': {'crops': [], 'buildings': []},
                'removed_assets': {'crops': [], 'buildings': []},
                'modified_assets': {'crops': [], 'buildings': []}
            }
            
            response = client.post("/api/asset-detection/compare",
                                 json=comparison_request,
                                 headers=auth_headers)
            
            assert response.status_code == 200
            result = response.json()
            assert 'changes' in result
            assert 'summary' in result


@pytest.mark.integration
class TestAssetDetectionIntegration:
    """Integration tests for asset detection workflow."""
    
    def test_complete_detection_workflow(self, client, auth_headers, db_session):
        """Test complete asset detection workflow from upload to results."""
        # 1. Upload satellite image
        image = Image.new('RGB', (256, 256), color='green')
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG')
        buffer.seek(0)
        
        files = {'file': ('test_satellite.jpg', buffer, 'image/jpeg')}
        data = {
            'coordinates': '[77.0, 28.0, 77.1, 28.1]',
            'resolution': '10',
            'capture_date': '2024-01-15',
            'claim_id': 'test-claim-workflow'
        }
        
        upload_response = client.post("/api/asset-detection/upload-image",
                                    files=files,
                                    data=data,
                                    headers=auth_headers)
        
        assert upload_response.status_code == 201
        image_id = upload_response.json()['image_id']
        
        # 2. Process detection
        detection_request = {
            'image_id': image_id,
            'detection_types': ['agricultural', 'infrastructure'],
            'confidence_threshold': 0.8,
            'claim_id': 'test-claim-workflow'
        }
        
        with patch('app.services.asset_detection_service.AssetDetectionService.process_satellite_imagery') as mock_process:
            mock_results = {
                'agricultural_assets': {
                    'crops': [
                        {
                            'bbox': [10, 10, 100, 100],
                            'confidence': 0.85,
                            'crop_type': 'rice',
                            'area_hectares': 2.5
                        }
                    ],
                    'water_bodies': []
                },
                'infrastructure_assets': {
                    'buildings': [
                        {
                            'bbox': [150, 150, 200, 200],
                            'confidence': 0.90,
                            'building_type': 'residential',
                            'area_sqm': 250
                        }
                    ],
                    'roads': []
                },
                'processing_time': 45.2
            }
            mock_process.return_value = mock_results
            
            process_response = client.post("/api/asset-detection/process",
                                         json=detection_request,
                                         headers=auth_headers)
            
            assert process_response.status_code == 202
            task_id = process_response.json()['task_id']
            
            # 3. Check results
            results_response = client.get(f"/api/asset-detection/results/{task_id}",
                                        headers=auth_headers)
            
            # In a real scenario, we might need to wait for processing
            # For testing, we'll mock the completed results
            if results_response.status_code == 200:
                results = results_response.json()
                assert 'status' in results
                assert 'results' in results
                
                # Verify detection results
                if results['status'] == 'completed':
                    detection_results = results['results']
                    assert 'agricultural_assets' in detection_results
                    assert 'infrastructure_assets' in detection_results
                    assert len(detection_results['agricultural_assets']['crops']) == 1
                    assert len(detection_results['infrastructure_assets']['buildings']) == 1