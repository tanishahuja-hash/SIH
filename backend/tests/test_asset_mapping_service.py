"""
Unit tests for Asset Mapping Service foundation.

Tests for service initialization, configuration loading, and basic functionality.
"""

import pytest
import asyncio
import numpy as np
from unittest.mock import Mock, patch, MagicMock
from PIL import Image
import io
import tempfile
import os
import json

from app.services.asset_mapping_service import AssetMappingService
from app.services.satellite_image_preprocessor import SatelliteImagePreprocessor
from app.utils.model_config import ModelConfig, YOLOConfig, UNetConfig, ResNetConfig
from app.models.detected_asset import DetectedAsset, AssetType


class TestAssetMappingService:
    """Test Asset Mapping Service initialization and basic functionality."""
    
    @pytest.fixture
    def mock_db_session(self):
        """Create mock database session."""
        return Mock()
    
    @pytest.fixture
    def asset_service(self, mock_db_session):
        """Create Asset Mapping Service instance with mocked dependencies."""
        with patch('app.services.asset_mapping_service.SatelliteImagePreprocessor'):
            with patch('app.services.asset_mapping_service.ModelConfig'):
                service = AssetMappingService(mock_db_session)
                return service
    
    @pytest.fixture
    def sample_image_data(self):
        """Create sample image data for testing."""
        # Create a simple RGB image
        image = Image.new('RGB', (256, 256), color='green')
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG')
        buffer.seek(0)
        return buffer.getvalue()
    
    def test_service_initialization(self, mock_db_session):
        """Test that AssetMappingService initializes correctly."""
        with patch('app.services.asset_mapping_service.SatelliteImagePreprocessor') as mock_preprocessor:
            with patch('app.services.asset_mapping_service.ModelConfig') as mock_config:
                service = AssetMappingService(mock_db_session)
                
                assert service.db_session == mock_db_session
                assert service.preprocessor is not None
                assert service.model_config is not None
                assert service._yolo_model is None  # Lazy loading
                assert service._unet_model is None  # Lazy loading
                assert service._resnet_model is None  # Lazy loading
                
                # Check processing stats initialization
                assert service.processing_stats['images_processed'] == 0
                assert service.processing_stats['assets_detected'] == 0
                assert service.processing_stats['processing_time_total'] == 0.0
    
    def test_yolo_model_lazy_loading(self, asset_service):
        """Test lazy loading of YOLOv8 model."""
        with patch('app.services.asset_mapping_service.YOLO') as mock_yolo:
            mock_model = Mock()
            mock_yolo.return_value = mock_model
            
            # First access should load the model
            model = asset_service.yolo_model
            assert model == mock_model
            mock_yolo.assert_called_once()
            
            # Second access should return cached model
            model2 = asset_service.yolo_model
            assert model2 == mock_model
            assert mock_yolo.call_count == 1  # Should not be called again
    
    def test_unet_model_lazy_loading(self, asset_service):
        """Test lazy loading of U-Net model."""
        with patch('app.services.asset_mapping_service.tf') as mock_tf:
            mock_model = Mock()
            asset_service._create_placeholder_unet_model = Mock(return_value=mock_model)
            
            # First access should load the model
            model = asset_service.unet_model
            assert model == mock_model
            
            # Second access should return cached model
            model2 = asset_service.unet_model
            assert model2 == mock_model
    
    def test_resnet_model_lazy_loading(self, asset_service):
        """Test lazy loading of ResNet-50 model."""
        with patch('app.services.asset_mapping_service.tf') as mock_tf:
            mock_model = Mock()
            asset_service._create_placeholder_resnet_model = Mock(return_value=mock_model)
            
            # First access should load the model
            model = asset_service.resnet_model
            assert model == mock_model
            
            # Second access should return cached model
            model2 = asset_service.resnet_model
            assert model2 == mock_model
    
    def test_model_loading_error_handling(self, asset_service):
        """Test error handling during model loading."""
        with patch('app.services.asset_mapping_service.YOLO') as mock_yolo:
            mock_yolo.side_effect = Exception("Model loading failed")
            
            with pytest.raises(RuntimeError, match="YOLOv8 model loading failed"):
                _ = asset_service.yolo_model
    
    @pytest.mark.asyncio
    async def test_process_satellite_image_basic(self, asset_service, sample_image_data):
        """Test basic satellite image processing workflow."""
        # Mock preprocessor
        mock_tiles = [np.random.rand(256, 256, 3) for _ in range(2)]
        asset_service.preprocessor.create_tiles = Mock(return_value=mock_tiles)
        
        # Mock detection pipeline
        mock_detection_results = {
            'object_detections': [{'detections': []}],
            'segmentation_results': [{'segmentation_map': [], 'class_percentages': {}}],
            'classification_results': [{'predicted_class': 0, 'confidence': 0.8}]
        }
        asset_service._run_detection_pipeline = Mock(return_value=mock_detection_results)
        
        # Mock result combination
        mock_combined_results = []
        asset_service._combine_model_outputs = Mock(return_value=mock_combined_results)
        
        coordinates = (77.0, 28.0, 77.1, 28.1)
        result = await asset_service.process_satellite_image(sample_image_data, coordinates)
        
        assert 'assets' in result
        assert 'processing_metadata' in result
        assert 'confidence_summary' in result
        
        # Verify method calls
        asset_service.preprocessor.create_tiles.assert_called_once()
        asset_service._run_detection_pipeline.assert_called_once_with(mock_tiles)
        asset_service._combine_model_outputs.assert_called_once_with(mock_detection_results)
    
    @pytest.mark.asyncio
    async def test_run_yolo_detection(self, asset_service):
        """Test YOLO detection on a tile."""
        # Create test tile
        test_tile = np.random.rand(256, 256, 3).astype(np.float32)
        
        # Mock YOLO model
        mock_yolo_model = Mock()
        mock_result = Mock()
        mock_box = Mock()
        mock_box.xyxy = [Mock()]
        mock_box.xyxy[0].cpu.return_value.numpy.return_value.tolist.return_value = [10, 10, 100, 100]
        mock_box.conf = [Mock()]
        mock_box.conf[0].cpu.return_value.numpy.return_value = 0.85
        mock_box.cls = [Mock()]
        mock_box.cls[0].cpu.return_value.numpy.return_value = 0
        
        mock_result.boxes = [mock_box]
        mock_yolo_model.return_value = [mock_result]
        mock_yolo_model.names = {0: 'agriculture'}
        
        asset_service._yolo_model = mock_yolo_model
        
        result = await asset_service._run_yolo_detection(test_tile)
        
        assert 'detections' in result
        assert len(result['detections']) == 1
        detection = result['detections'][0]
        assert detection['bbox'] == [10, 10, 100, 100]
        assert detection['confidence'] == 0.85
        assert detection['class_name'] == 'agriculture'
    
    @pytest.mark.asyncio
    async def test_run_unet_segmentation(self, asset_service):
        """Test U-Net segmentation on a tile."""
        # Create test tile
        test_tile = np.random.rand(256, 256, 3).astype(np.float32)
        
        # Mock U-Net model
        mock_unet_model = Mock()
        mock_prediction = np.random.rand(1, 256, 256, 5)  # 5 classes
        mock_unet_model.predict.return_value = mock_prediction
        
        asset_service._unet_model = mock_unet_model
        asset_service.model_config.unet_config.classes = ['forest', 'agriculture', 'water', 'urban', 'barren']
        
        result = await asset_service._run_unet_segmentation(test_tile)
        
        assert 'segmentation_map' in result
        assert 'class_percentages' in result
        assert len(result['class_percentages']) == 5
        
        # Check that percentages sum to approximately 1
        total_percentage = sum(result['class_percentages'].values())
        assert abs(total_percentage - 1.0) < 0.01
    
    @pytest.mark.asyncio
    async def test_run_resnet_classification(self, asset_service):
        """Test ResNet classification on a tile."""
        # Create test tile
        test_tile = np.random.rand(256, 256, 3).astype(np.float32)
        
        # Mock ResNet model
        mock_resnet_model = Mock()
        mock_prediction = np.array([[0.1, 0.2, 0.6, 0.1]])  # 4 classes, class 2 has highest probability
        mock_resnet_model.predict.return_value = mock_prediction
        
        asset_service._resnet_model = mock_resnet_model
        
        result = await asset_service._run_resnet_classification(test_tile)
        
        assert 'predicted_class' in result
        assert 'confidence' in result
        assert 'class_probabilities' in result
        
        assert result['predicted_class'] == 2  # Highest probability class
        assert result['confidence'] == 0.6
        assert len(result['class_probabilities']) == 4
    
    def test_combine_model_outputs(self, asset_service):
        """Test combination of outputs from multiple CV models."""
        detection_results = {
            'object_detections': [
                {
                    'detections': [
                        {
                            'bbox': [10, 10, 100, 100],
                            'confidence': 0.85,
                            'class_name': 'agriculture',
                            'class_id': 0
                        }
                    ]
                }
            ],
            'segmentation_results': [
                {
                    'class_percentages': {
                        'forest': 0.6,
                        'agriculture': 0.3,
                        'water': 0.1
                    }
                }
            ],
            'classification_results': [
                {
                    'predicted_class': 1,
                    'confidence': 0.8,
                    'class_probabilities': [0.1, 0.8, 0.1]
                }
            ]
        }
        
        combined_results = asset_service._combine_model_outputs(detection_results)
        
        # Should have detections from all three models
        assert len(combined_results) >= 3
        
        # Check YOLO detection
        yolo_detection = next(asset for asset in combined_results if asset['source_model'] == 'yolov8')
        assert yolo_detection['detection_method'] == 'object_detection'
        assert yolo_detection['confidence_score'] == 0.85
        assert yolo_detection['bbox'] == [10, 10, 100, 100]
        
        # Check U-Net segmentation (should include forest and agriculture, exclude water due to low percentage)
        unet_detections = [asset for asset in combined_results if asset['source_model'] == 'unet']
        assert len(unet_detections) >= 2  # forest and agriculture
        
        # Check ResNet classification
        resnet_detection = next(asset for asset in combined_results if asset['source_model'] == 'resnet50')
        assert resnet_detection['detection_method'] == 'classification'
        assert resnet_detection['confidence_score'] == 0.8
    
    def test_asset_type_mapping(self, asset_service):
        """Test mapping of model classes to asset types."""
        # Test YOLO class mapping
        assert asset_service._map_yolo_class_to_asset_type('agriculture') == AssetType.AGRICULTURE
        assert asset_service._map_yolo_class_to_asset_type('settlement') == AssetType.SETTLEMENT
        assert asset_service._map_yolo_class_to_asset_type('water_body') == AssetType.WATER_BODY
        assert asset_service._map_yolo_class_to_asset_type('forest') == AssetType.FOREST
        assert asset_service._map_yolo_class_to_asset_type('unknown') == AssetType.INFRASTRUCTURE  # Default
        
        # Test U-Net class mapping
        assert asset_service._map_unet_class_to_asset_type('forest') == AssetType.FOREST
        assert asset_service._map_unet_class_to_asset_type('agriculture') == AssetType.AGRICULTURE
        assert asset_service._map_unet_class_to_asset_type('water') == AssetType.WATER_BODY
        assert asset_service._map_unet_class_to_asset_type('urban') == AssetType.SETTLEMENT
        
        # Test ResNet class mapping
        assert asset_service._map_resnet_class_to_asset_type(0) == AssetType.FOREST
        assert asset_service._map_resnet_class_to_asset_type(2) == AssetType.AGRICULTURE
        assert asset_service._map_resnet_class_to_asset_type(4) == AssetType.WATER_BODY
        assert asset_service._map_resnet_class_to_asset_type(7) == AssetType.SETTLEMENT
    
    def test_confidence_summary_calculation(self, asset_service):
        """Test confidence summary statistics calculation."""
        # Test with empty assets
        empty_summary = asset_service._calculate_confidence_summary([])
        assert empty_summary['mean_confidence'] == 0.0
        assert empty_summary['min_confidence'] == 0.0
        assert empty_summary['max_confidence'] == 0.0
        
        # Test with sample assets
        assets = [
            {'confidence_score': 0.8},
            {'confidence_score': 0.9},
            {'confidence_score': 0.7},
            {'confidence_score': 0.85}
        ]
        
        summary = asset_service._calculate_confidence_summary(assets)
        assert summary['mean_confidence'] == 0.8125
        assert summary['min_confidence'] == 0.7
        assert summary['max_confidence'] == 0.9
        assert summary['total_detections'] == 4
        assert 'std_confidence' in summary
    
    def test_processing_stats_update(self, asset_service):
        """Test processing statistics update."""
        initial_stats = asset_service.get_processing_stats()
        assert initial_stats['images_processed'] == 0
        assert initial_stats['assets_detected'] == 0
        assert initial_stats['average_processing_time'] == 0.0
        
        # Update stats
        asset_service._update_processing_stats(5.2, 10)
        asset_service._update_processing_stats(3.8, 8)
        
        updated_stats = asset_service.get_processing_stats()
        assert updated_stats['images_processed'] == 2
        assert updated_stats['assets_detected'] == 18
        assert updated_stats['processing_time_total'] == 9.0
        assert updated_stats['last_processing_time'] == 3.8
        assert updated_stats['average_processing_time'] == 4.5
        assert updated_stats['average_assets_per_image'] == 9.0
    
    def test_processing_metadata_creation(self, asset_service):
        """Test processing metadata creation."""
        coordinates = (77.0, 28.0, 77.1, 28.1)
        metadata = asset_service._create_processing_metadata(
            processing_time=5.2,
            num_tiles=4,
            satellite_source="Sentinel-2",
            coordinates=coordinates
        )
        
        assert metadata['processing_time_seconds'] == 5.2
        assert metadata['num_tiles_processed'] == 4
        assert metadata['satellite_source'] == "Sentinel-2"
        assert metadata['coordinates'] == coordinates
        assert 'model_versions' in metadata
        assert 'processing_timestamp' in metadata
        assert 'tile_size' in metadata


class TestSatelliteImagePreprocessor:
    """Test Satellite Image Preprocessor functionality."""
    
    @pytest.fixture
    def preprocessor(self):
        """Create SatelliteImagePreprocessor instance."""
        return SatelliteImagePreprocessor()
    
    @pytest.fixture
    def sample_image_data(self):
        """Create sample image data for testing."""
        image = Image.new('RGB', (512, 512), color='green')
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG')
        buffer.seek(0)
        return buffer.getvalue()
    
    def test_preprocessor_initialization(self, preprocessor):
        """Test preprocessor initialization."""
        assert preprocessor.supported_formats == ['.tif', '.tiff', '.jpg', '.jpeg', '.png']
        assert preprocessor.default_tile_size == 512
        assert preprocessor.default_overlap == 64
        assert preprocessor.max_image_size == 10000
    
    @pytest.mark.asyncio
    async def test_load_image_from_bytes(self, preprocessor, sample_image_data):
        """Test loading image from bytes."""
        image = await preprocessor._load_image_from_bytes(sample_image_data)
        
        assert isinstance(image, Image.Image)
        assert image.mode == 'RGB'
        assert image.size == (512, 512)
    
    def test_validate_image_dimensions(self, preprocessor):
        """Test image dimension validation."""
        # Valid dimensions
        valid_image = Image.new('RGB', (1000, 1000))
        assert preprocessor._validate_image_dimensions(valid_image) is True
        
        # Too large
        large_image = Image.new('RGB', (15000, 15000))
        assert preprocessor._validate_image_dimensions(large_image) is False
        
        # Too small
        small_image = Image.new('RGB', (32, 32))
        assert preprocessor._validate_image_dimensions(small_image) is False
    
    def test_generate_tiles(self, preprocessor):
        """Test tile generation from image array."""
        # Create test image array
        image_array = np.random.rand(1024, 1024, 3).astype(np.float32)
        
        tiles = preprocessor._generate_tiles(image_array, tile_size=256, overlap=32)
        
        # Should generate multiple tiles
        assert len(tiles) > 1
        
        # Each tile should have correct dimensions
        for tile in tiles:
            assert tile.shape == (256, 256, 3)
    
    def test_normalize_tile(self, preprocessor):
        """Test tile normalization."""
        # Test uint8 normalization
        uint8_tile = np.random.randint(0, 255, (256, 256, 3), dtype=np.uint8)
        normalized = preprocessor._normalize_tile(uint8_tile)
        
        assert normalized.dtype == np.float32
        assert 0 <= normalized.min() <= 1
        assert 0 <= normalized.max() <= 1
        
        # Test uint16 normalization
        uint16_tile = np.random.randint(0, 65535, (256, 256, 3), dtype=np.uint16)
        normalized = preprocessor._normalize_tile(uint16_tile)
        
        assert normalized.dtype == np.float32
        assert 0 <= normalized.min() <= 1
        assert 0 <= normalized.max() <= 1
    
    def test_normalize_to_uint8(self, preprocessor):
        """Test normalization to uint8 range."""
        # Test with float array
        float_array = np.random.rand(256, 256, 3).astype(np.float32)
        uint8_array = preprocessor._normalize_to_uint8(float_array)
        
        assert uint8_array.dtype == np.uint8
        assert uint8_array.min() >= 0
        assert uint8_array.max() <= 255
        
        # Test with already uint8 array
        original_uint8 = np.random.randint(0, 255, (256, 256, 3), dtype=np.uint8)
        result = preprocessor._normalize_to_uint8(original_uint8)
        
        assert np.array_equal(result, original_uint8)
    
    @pytest.mark.asyncio
    async def test_create_tiles_workflow(self, preprocessor, sample_image_data):
        """Test complete tile creation workflow."""
        tiles = await preprocessor.create_tiles(
            sample_image_data,
            tile_size=256,
            overlap=32,
            normalize=True
        )
        
        assert len(tiles) > 0
        
        # Check tile properties
        for tile in tiles:
            assert tile.shape == (256, 256, 3)
            assert tile.dtype == np.float32
            assert 0 <= tile.min() <= 1
            assert 0 <= tile.max() <= 1
    
    def test_model_specific_preprocessing(self, preprocessor):
        """Test preprocessing for specific models."""
        test_tile = np.random.rand(512, 512, 3).astype(np.float32)
        
        # Test YOLO preprocessing
        yolo_tile = preprocessor.preprocess_for_yolo(test_tile)
        assert yolo_tile.dtype == np.uint8
        assert yolo_tile.shape == (512, 512, 3)
        
        # Test U-Net preprocessing
        unet_tile = preprocessor.preprocess_for_unet(test_tile, target_size=(256, 256))
        assert unet_tile.dtype == np.float32
        assert unet_tile.shape == (256, 256, 3)
        
        # Test ResNet preprocessing
        resnet_tile = preprocessor.preprocess_for_resnet(test_tile, target_size=(224, 224))
        assert resnet_tile.dtype == np.float32
        assert resnet_tile.shape == (224, 224, 3)
    
    def test_calculate_tile_coordinates(self, preprocessor):
        """Test tile coordinate calculation."""
        image_bounds = (77.0, 28.0, 77.1, 28.1)
        image_width = 1000
        image_height = 1000
        
        tile_bounds = preprocessor.calculate_tile_coordinates(
            tile_index=0,
            tile_size=256,
            overlap=32,
            image_bounds=image_bounds,
            image_width=image_width,
            image_height=image_height
        )
        
        assert len(tile_bounds) == 4
        min_lon, min_lat, max_lon, max_lat = tile_bounds
        
        # Bounds should be within original image bounds
        assert image_bounds[0] <= min_lon <= max_lon <= image_bounds[2]
        assert image_bounds[1] <= min_lat <= max_lat <= image_bounds[3]
    
    def test_get_preprocessing_stats(self, preprocessor):
        """Test preprocessing statistics retrieval."""
        stats = preprocessor.get_preprocessing_stats()
        
        assert 'supported_formats' in stats
        assert 'default_tile_size' in stats
        assert 'default_overlap' in stats
        assert 'max_image_size' in stats
        assert 'enhancement_enabled' in stats
        assert 'normalization_enabled' in stats


class TestModelConfig:
    """Test Model Configuration management."""
    
    @pytest.fixture
    def temp_config_file(self):
        """Create temporary configuration file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            config_data = {
                'yolo': {
                    'model_path': 'test_yolo.pt',
                    'confidence_threshold': 0.8,
                    'classes': ['test_class1', 'test_class2']
                },
                'unet': {
                    'model_path': 'test_unet.pt',
                    'input_size': [512, 512],
                    'classes': ['class1', 'class2', 'class3']
                },
                'processing': {
                    'tile_size': 1024,
                    'enable_gpu': False
                }
            }
            json.dump(config_data, f)
            temp_file = f.name
        
        yield temp_file
        
        # Cleanup
        os.unlink(temp_file)
    
    def test_model_config_initialization(self):
        """Test ModelConfig initialization with defaults."""
        config = ModelConfig()
        
        assert isinstance(config.yolo_config, YOLOConfig)
        assert isinstance(config.unet_config, UNetConfig)
        assert isinstance(config.resnet_config, ResNetConfig)
        
        assert config.tile_size == 512
        assert config.tile_overlap == 64
        assert config.enable_gpu is True
    
    def test_model_config_from_file(self, temp_config_file):
        """Test ModelConfig loading from file."""
        config = ModelConfig(temp_config_file)
        
        assert config.yolo_config.model_path == 'test_yolo.pt'
        assert config.yolo_config.confidence_threshold == 0.8
        assert config.yolo_config.classes == ['test_class1', 'test_class2']
        
        assert config.unet_config.model_path == 'test_unet.pt'
        assert config.unet_config.input_size == (512, 512)
        assert config.unet_config.classes == ['class1', 'class2', 'class3']
        
        assert config.tile_size == 1024
        assert config.enable_gpu is False
    
    def test_config_validation(self):
        """Test configuration validation."""
        config = ModelConfig()
        
        # Test invalid confidence thresholds
        config.yolo_config.confidence_threshold = 1.5  # Invalid
        config.unet_config.confidence_threshold = -0.1  # Invalid
        config.resnet_config.confidence_threshold = 0.5  # Valid
        
        config._validate_config()
        
        # Should be corrected to defaults
        assert config.yolo_config.confidence_threshold == 0.7
        assert config.unet_config.confidence_threshold == 0.5
        assert config.resnet_config.confidence_threshold == 0.5  # Should remain unchanged
    
    def test_confidence_threshold_update(self):
        """Test updating confidence thresholds."""
        config = ModelConfig()
        
        config.update_confidence_thresholds(
            yolo_threshold=0.9,
            unet_threshold=0.6,
            resnet_threshold=0.8
        )
        
        assert config.yolo_config.confidence_threshold == 0.9
        assert config.unet_config.confidence_threshold == 0.6
        assert config.resnet_config.confidence_threshold == 0.8
        
        # Test invalid threshold (should be ignored)
        config.update_confidence_thresholds(yolo_threshold=1.5)
        assert config.yolo_config.confidence_threshold == 0.9  # Should remain unchanged
    
    def test_class_mappings(self):
        """Test class ID to name mappings."""
        config = ModelConfig()
        
        yolo_mapping = config.get_yolo_class_mapping()
        assert isinstance(yolo_mapping, dict)
        assert 0 in yolo_mapping
        assert yolo_mapping[0] == config.yolo_config.classes[0]
        
        unet_mapping = config.get_unet_class_mapping()
        assert isinstance(unet_mapping, dict)
        assert 0 in unet_mapping
        assert unet_mapping[0] == config.unet_config.classes[0]
    
    def test_config_serialization(self):
        """Test configuration serialization to dictionary."""
        config = ModelConfig()
        config_dict = config.to_dict()
        
        assert 'yolo' in config_dict
        assert 'unet' in config_dict
        assert 'resnet' in config_dict
        assert 'processing' in config_dict
        
        # Check YOLO config
        assert 'model_path' in config_dict['yolo']
        assert 'confidence_threshold' in config_dict['yolo']
        assert 'classes' in config_dict['yolo']
        
        # Check processing config
        assert 'tile_size' in config_dict['processing']
        assert 'enable_gpu' in config_dict['processing']
    
    def test_hardware_optimization(self):
        """Test hardware-based optimization."""
        config = ModelConfig()
        
        with patch('torch.cuda.is_available', return_value=True):
            with patch('torch.cuda.get_device_properties') as mock_props:
                # Mock GPU with 8GB memory
                mock_device = Mock()
                mock_device.total_memory = 8 * 1024**3  # 8GB in bytes
                mock_props.return_value = mock_device
                
                with patch('tensorflow.config.list_physical_devices', return_value=['GPU:0']):
                    config.optimize_for_hardware()
                    
                    assert config.enable_gpu is True
                    assert config.max_concurrent_tiles == 8  # Should be optimized for 8GB GPU
                    assert config.unet_config.batch_size == 2
                    assert config.resnet_config.batch_size == 4
    
    def test_get_processing_config(self):
        """Test getting processing configuration."""
        config = ModelConfig()
        processing_config = config.get_processing_config()
        
        assert 'tile_size' in processing_config
        assert 'tile_overlap' in processing_config
        assert 'max_concurrent_tiles' in processing_config
        assert 'enable_gpu' in processing_config
        assert 'gpu_memory_limit' in processing_config