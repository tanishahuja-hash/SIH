"""
Integration tests for Asset Mapping API endpoints.

Tests the complete asset mapping API functionality including satellite image processing,
background job handling, and asset retrieval endpoints.
"""

import pytest
import asyncio
import json
import io
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient
from PIL import Image
import numpy as np

from app.main import app
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.detected_asset import DetectedAsset, AssetType
from app.models.administrative import Village


class TestAssetMappingAPI:
    """Test class for Asset Mapping API endpoints."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def mock_user(self):
        """Create mock user for authentication."""
        user = Mock(spec=User)
        user.id = "test-user-id"
        user.username = "testuser"
        user.email = "test@example.com"
        return user
    
    @pytest.fixture
    def mock_db(self):
        """Create mock database session."""
        return Mock()
    
    @pytest.fixture
    def sample_image_data(self):
        """Create sample image data for testing."""
        # Create a simple test image
        image = Image.new('RGB', (256, 256), color='green')
        img_byte_arr = io.BytesIO()
        image.save(img_byte_arr, format='JPEG')
        return img_byte_arr.getvalue()
    
    @pytest.fixture
    def sample_coordinates(self):
        """Sample coordinates for testing."""
        return {
            "min_longitude": 77.0,
            "min_latitude": 20.0,
            "max_longitude": 77.1,
            "max_latitude": 20.1
        }
    
    @pytest.fixture
    def mock_village(self):
        """Create mock village."""
        village = Mock(spec=Village)
        village.id = "test-village-id"
        village.name = "Test Village"
        return village
    
    @pytest.fixture
    def mock_detected_assets(self):
        """Create mock detected assets."""
        assets = []
        for i in range(3):
            asset = Mock(spec=DetectedAsset)
            asset.id = f"asset-{i}"
            asset.asset_type = AssetType.AGRICULTURE.value
            asset.village_id = "test-village-id"
            asset.confidence_score = 0.85
            asset.detection_date = "2024-01-01T00:00:00"
            asset.to_dict.return_value = {
                'id': f"asset-{i}",
                'asset_type': AssetType.AGRICULTURE.value,
                'village_id': "test-village-id",
                'confidence_score': 0.85,
                'detection_date': "2024-01-01T00:00:00",
                'metadata': {}
            }
            assets.append(asset)
        return assets
    
    def test_analyze_satellite_image_small_file(self, client, mock_user, mock_db, sample_image_data, sample_coordinates):
        """Test satellite image analysis for small files (immediate processing)."""
        
        # Mock dependencies
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.api.v1.endpoints.asset_mapping.get_db', return_value=mock_db), \
             patch('app.services.asset_mapping_service.AssetMappingService') as mock_service:
            
            # Mock service response
            mock_service_instance = mock_service.return_value
            mock_service_instance.process_satellite_image = AsyncMock(return_value={
                'assets': [
                    {
                        'asset_type': AssetType.AGRICULTURE.value,
                        'detection_method': 'object_detection',
                        'confidence_score': 0.85,
                        'source_model': 'yolov8',
                        'metadata': {'yolo_class': 'agriculture'},
                        'bbox': [10, 10, 50, 50]
                    }
                ],
                'processing_metadata': {
                    'processing_time_seconds': 2.5,
                    'num_tiles_processed': 4,
                    'satellite_source': 'test',
                    'coordinates': [77.0, 20.0, 77.1, 20.1],
                    'model_versions': {'yolo': 'yolov8n'},
                    'processing_timestamp': '2024-01-01T00:00:00',
                    'tile_size': 512
                },
                'confidence_summary': {
                    'mean_confidence': 0.85,
                    'min_confidence': 0.85,
                    'max_confidence': 0.85,
                    'std_confidence': 0.0,
                    'total_detections': 1
                }
            })
            
            # Prepare request data
            files = {'image_file': ('test.jpg', sample_image_data, 'image/jpeg')}
            data = {
                'coordinates': json.dumps(sample_coordinates),
                'village_id': 'test-village-id',
                'satellite_source': 'test',
                'priority': 'normal'
            }
            
            # Make request
            response = client.post('/api/v1/assets/analyze', files=files, data=data)
            
            # Assertions
            assert response.status_code == 200
            result = response.json()
            
            assert result['status'] == 'completed'
            assert len(result['assets']) == 1
            assert result['assets'][0]['asset_type'] == AssetType.AGRICULTURE.value
            assert result['assets'][0]['confidence_score'] == 0.85
            assert result['processing_metadata']['processing_time_seconds'] == 2.5
            assert result['confidence_summary']['total_detections'] == 1
    
    def test_analyze_satellite_image_large_file(self, client, mock_user, mock_db, sample_coordinates):
        """Test satellite image analysis for large files (background processing)."""
        
        # Create large image data (simulate > 10MB)
        large_image_data = b'x' * (11 * 1024 * 1024)  # 11MB of data
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.api.v1.endpoints.asset_mapping.get_db', return_value=mock_db), \
             patch('app.core.redis_client.redis_client.set_hash', new_callable=AsyncMock) as mock_redis:
            
            # Prepare request data
            files = {'image_file': ('large_test.jpg', large_image_data, 'image/jpeg')}
            data = {
                'coordinates': json.dumps(sample_coordinates),
                'village_id': 'test-village-id',
                'satellite_source': 'test',
                'priority': 'high'
            }
            
            # Make request
            response = client.post('/api/v1/assets/analyze', files=files, data=data)
            
            # Assertions
            assert response.status_code == 200
            result = response.json()
            
            assert result['status'] == 'queued'
            assert 'job_id' in result
            assert 'background processing' in result['message']
            assert mock_redis.called
    
    def test_analyze_satellite_image_invalid_file(self, client, mock_user, mock_db, sample_coordinates):
        """Test satellite image analysis with invalid file type."""
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.api.v1.endpoints.asset_mapping.get_db', return_value=mock_db):
            
            # Prepare request with text file instead of image
            files = {'image_file': ('test.txt', b'not an image', 'text/plain')}
            data = {
                'coordinates': json.dumps(sample_coordinates),
                'satellite_source': 'test'
            }
            
            # Make request
            response = client.post('/api/v1/assets/analyze', files=files, data=data)
            
            # Assertions
            assert response.status_code == 400
            assert 'File must be an image' in response.json()['detail']
    
    def test_analyze_satellite_image_invalid_coordinates(self, client, mock_user, mock_db, sample_image_data):
        """Test satellite image analysis with invalid coordinates."""
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.api.v1.endpoints.asset_mapping.get_db', return_value=mock_db):
            
            # Prepare request with invalid coordinates
            files = {'image_file': ('test.jpg', sample_image_data, 'image/jpeg')}
            data = {
                'coordinates': 'invalid json',
                'satellite_source': 'test'
            }
            
            # Make request
            response = client.post('/api/v1/assets/analyze', files=files, data=data)
            
            # Assertions
            assert response.status_code == 400
            assert 'Invalid coordinates format' in response.json()['detail']
    
    def test_get_job_status_success(self, client, mock_user):
        """Test getting job status successfully."""
        
        job_id = "test-job-123"
        job_info = {
            'status': 'processing',
            'progress': 0.5,
            'message': 'Processing in progress',
            'created_at': '2024-01-01T00:00:00',
            'user_id': 'test-user-id'
        }
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.core.redis_client.redis_client.get_hash', new_callable=AsyncMock, return_value=job_info):
            
            # Make request
            response = client.get(f'/api/v1/assets/job/{job_id}')
            
            # Assertions
            assert response.status_code == 200
            result = response.json()
            
            assert result['job_id'] == job_id
            assert result['status'] == 'processing'
            assert result['progress'] == 0.5
            assert result['message'] == 'Processing in progress'
    
    def test_get_job_status_not_found(self, client, mock_user):
        """Test getting job status for non-existent job."""
        
        job_id = "non-existent-job"
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.core.redis_client.redis_client.get_hash', new_callable=AsyncMock, return_value=None):
            
            # Make request
            response = client.get(f'/api/v1/assets/job/{job_id}')
            
            # Assertions
            assert response.status_code == 404
            assert 'Job not found' in response.json()['detail']
    
    def test_get_job_status_access_denied(self, client, mock_user):
        """Test getting job status with access denied."""
        
        job_id = "other-user-job"
        job_info = {
            'status': 'processing',
            'user_id': 'other-user-id'  # Different user
        }
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.core.redis_client.redis_client.get_hash', new_callable=AsyncMock, return_value=job_info):
            
            # Make request
            response = client.get(f'/api/v1/assets/job/{job_id}')
            
            # Assertions
            assert response.status_code == 403
            assert 'Access denied' in response.json()['detail']
    
    def test_get_village_assets_success(self, client, mock_user, mock_db, mock_village, mock_detected_assets):
        """Test getting village assets successfully."""
        
        village_id = "test-village-id"
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.api.v1.endpoints.asset_mapping.get_db', return_value=mock_db):
            
            # Mock database queries
            mock_db.query.return_value.filter.return_value.first.return_value = mock_village
            mock_db.query.return_value.filter.return_value.limit.return_value.all.return_value = mock_detected_assets
            
            # Make request
            response = client.get(f'/api/v1/assets/village/{village_id}')
            
            # Assertions
            assert response.status_code == 200
            result = response.json()
            
            assert result['village_id'] == village_id
            assert result['village_name'] == 'Test Village'
            assert result['total_assets'] == 3
            assert len(result['assets']) == 3
            assert AssetType.AGRICULTURE.value in result['assets_by_type']
    
    def test_get_village_assets_not_found(self, client, mock_user, mock_db):
        """Test getting assets for non-existent village."""
        
        village_id = "non-existent-village"
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.api.v1.endpoints.asset_mapping.get_db', return_value=mock_db):
            
            # Mock village not found
            mock_db.query.return_value.filter.return_value.first.return_value = None
            
            # Make request
            response = client.get(f'/api/v1/assets/village/{village_id}')
            
            # Assertions
            assert response.status_code == 404
            assert 'Village not found' in response.json()['detail']
    
    def test_get_village_assets_with_filters(self, client, mock_user, mock_db, mock_village, mock_detected_assets):
        """Test getting village assets with filters."""
        
        village_id = "test-village-id"
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.api.v1.endpoints.asset_mapping.get_db', return_value=mock_db):
            
            # Mock database queries
            mock_db.query.return_value.filter.return_value.first.return_value = mock_village
            mock_db.query.return_value.filter.return_value.limit.return_value.all.return_value = mock_detected_assets
            
            # Make request with filters
            response = client.get(
                f'/api/v1/assets/village/{village_id}',
                params={
                    'asset_type': AssetType.AGRICULTURE.value,
                    'confidence_threshold': 0.8,
                    'limit': 50
                }
            )
            
            # Assertions
            assert response.status_code == 200
            result = response.json()
            
            assert result['village_id'] == village_id
            assert len(result['assets']) == 3
    
    def test_get_processing_statistics(self, client, mock_user, mock_db):
        """Test getting processing statistics."""
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.api.v1.endpoints.asset_mapping.get_db', return_value=mock_db), \
             patch('app.services.asset_mapping_service.AssetMappingService') as mock_service:
            
            # Mock service stats
            mock_service_instance = mock_service.return_value
            mock_service_instance.get_processing_stats.return_value = {
                'images_processed': 10,
                'assets_detected': 50,
                'processing_time_total': 100.0,
                'average_processing_time': 10.0,
                'average_assets_per_image': 5.0
            }
            
            # Mock database queries
            mock_db.query.return_value.count.return_value = 100
            mock_db.query.return_value.filter.return_value.count.return_value = 80
            
            # Make request
            response = client.get('/api/v1/assets/statistics/processing')
            
            # Assertions
            assert response.status_code == 200
            result = response.json()
            
            assert 'processing_stats' in result
            assert 'database_stats' in result
            assert result['processing_stats']['images_processed'] == 10
            assert result['database_stats']['total_assets'] == 100
            assert result['system_status'] == 'operational'
    
    def test_cancel_job_success(self, client, mock_user):
        """Test cancelling a job successfully."""
        
        job_id = "test-job-123"
        job_info = {
            'status': 'queued',
            'user_id': 'test-user-id',
            'message': 'Job queued'
        }
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.core.redis_client.redis_client.get_hash', new_callable=AsyncMock, return_value=job_info), \
             patch('app.core.redis_client.redis_client.set_hash', new_callable=AsyncMock) as mock_set_hash:
            
            # Make request
            response = client.delete(f'/api/v1/assets/job/{job_id}')
            
            # Assertions
            assert response.status_code == 200
            assert 'cancelled successfully' in response.json()['message']
            assert mock_set_hash.called
    
    def test_cancel_job_already_completed(self, client, mock_user):
        """Test cancelling an already completed job."""
        
        job_id = "completed-job"
        job_info = {
            'status': 'completed',
            'user_id': 'test-user-id'
        }
        
        with patch('app.api.v1.endpoints.asset_mapping.get_current_user', return_value=mock_user), \
             patch('app.core.redis_client.redis_client.get_hash', new_callable=AsyncMock, return_value=job_info):
            
            # Make request
            response = client.delete(f'/api/v1/assets/job/{job_id}')
            
            # Assertions
            assert response.status_code == 400
            assert 'Cannot cancel completed' in response.json()['detail']


class TestBackgroundJobProcessing:
    """Test class for background job processing functionality."""
    
    @pytest.mark.asyncio
    async def test_process_satellite_image_job_success(self, mock_db):
        """Test successful background job processing."""
        
        from app.api.v1.endpoints.asset_mapping import process_satellite_image_job
        
        job_id = "test-job-123"
        image_data = b"fake image data"
        coordinates = (77.0, 20.0, 77.1, 20.1)
        village_id = "test-village-id"
        satellite_source = "test"
        user_id = "test-user-id"
        
        with patch('app.services.asset_mapping_service.AssetMappingService') as mock_service, \
             patch('app.core.redis_client.redis_client.set_hash', new_callable=AsyncMock) as mock_redis:
            
            # Mock service response
            mock_service_instance = mock_service.return_value
            mock_service_instance.process_satellite_image = AsyncMock(return_value={
                'assets': [
                    {
                        'asset_type': AssetType.AGRICULTURE.value,
                        'confidence_score': 0.85,
                        'metadata': {}
                    }
                ]
            })
            
            # Run background job
            await process_satellite_image_job(
                job_id=job_id,
                image_data=image_data,
                coordinates=coordinates,
                village_id=village_id,
                satellite_source=satellite_source,
                user_id=user_id,
                db=mock_db
            )
            
            # Assertions
            assert mock_service_instance.process_satellite_image.called
            assert mock_redis.call_count >= 3  # Multiple status updates
            mock_db.add.assert_called()
            mock_db.commit.assert_called()
    
    @pytest.mark.asyncio
    async def test_process_satellite_image_job_failure(self, mock_db):
        """Test background job processing with failure."""
        
        from app.api.v1.endpoints.asset_mapping import process_satellite_image_job
        
        job_id = "test-job-123"
        image_data = b"fake image data"
        coordinates = (77.0, 20.0, 77.1, 20.1)
        village_id = "test-village-id"
        satellite_source = "test"
        user_id = "test-user-id"
        
        with patch('app.services.asset_mapping_service.AssetMappingService') as mock_service, \
             patch('app.core.redis_client.redis_client.set_hash', new_callable=AsyncMock) as mock_redis:
            
            # Mock service failure
            mock_service_instance = mock_service.return_value
            mock_service_instance.process_satellite_image = AsyncMock(
                side_effect=Exception("Processing failed")
            )
            
            # Run background job
            await process_satellite_image_job(
                job_id=job_id,
                image_data=image_data,
                coordinates=coordinates,
                village_id=village_id,
                satellite_source=satellite_source,
                user_id=user_id,
                db=mock_db
            )
            
            # Assertions
            assert mock_service_instance.process_satellite_image.called
            # Should have called Redis to update status to failed
            mock_redis.assert_called()
            # Check that the last call was for failure status
            last_call_args = mock_redis.call_args_list[-1]
            assert 'failed' in str(last_call_args)


if __name__ == "__main__":
    pytest.main([__file__])