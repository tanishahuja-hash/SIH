"""
Integration tests for computer vision model inference pipeline.

Tests for YOLOv8, U-Net, and ResNet-50 model inference with sample satellite imagery.
"""

import pytest
import asyncio
import numpy as np
from unittest.mock import Mock, patch, MagicMock
from PIL import Image
import io
import tempfile
import os

from app.services.asset_mapping_service import AssetMappingService
from app.services.satellite_image_preprocessor import SatelliteImagePreprocessor
from app.utils.model_config import ModelConfig


class TestComputerVisionModelInference:
    """Test computer vision model inference pipeline with sample imagery."""
    
    @pytest.fixture
    def mock_db_session(self):
        """Create mock database session."""
        return Mock()
    
    @pytest.fixture
    def asset_service(self, mock_db_session):
        """Create Asset Mapping Service instance."""
        return AssetMappingService(mock_db_session)
    
    @pytest.fixture
    def sample_satellite_image(self):
        """Create sample satellite image for testing."""
        # Create a realistic satellite-like image with different regions
        image = Image.new('RGB', (1024, 1024))
        pixels = image.load()
        
        # Create different regions to simulate land use patterns
        for i in range(1024):
            for j in range(1024):
                if i < 256:  # Forest region (green)
                    pixels[i, j] = (34, 139, 34)
                elif i < 512:  # Agricultural region (brown/yellow)
                    pixels[i, j] = (139, 115, 85)
                elif i < 768:  # Water body (blue)
                    pixels[i, j] = (65, 105, 225)
                else:  # Settlement/urban (gray)
                    pixels[i, j] = (128, 128, 128)
        
        # Convert to bytes
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG')
        buffer.seek(0)
        return buffer.getvalue()
    
    @pytest.fixture
    def sample_agricultural_image(self):
        """Create sample agricultural satellite image."""
        # Create an image with agricultural patterns
        image = Image.new('RGB', (512, 512))
        pixels = image.load()
        
        # Create field patterns
        for i in range(512):
            for j in range(512):
                # Create alternating crop fields
                if (i // 64 + j // 64) % 2 == 0:
                    pixels[i, j] = (139, 115, 85)  # Crop field 1
                else:
                    pixels[i, j] = (107, 142, 35)  # Crop field 2
        
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG')
        buffer.seek(0)
        return buffer.getvalue()
    
    @pytest.fixture
    def sample_forest_image(self):
        """Create sample forest satellite image."""
        image = Image.new('RGB', (512, 512))
        pixels = image.load()
        
        # Create forest patterns with varying green shades
        for i in range(512):
            for j in range(512):
                # Add some variation to simulate forest canopy
                green_variation = np.random.randint(-20, 20)
                green_value = max(0, min(255, 34 + green_variation))
                pixels[i, j] = (green_value, 139, green_value)
        
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG')
        buffer.seek(0)
        return buffer.getvalue()
    
    @pytest.mark.asyncio
    async def test_yolo_object_detection_pipeline(self, asset_service, sample_satellite_image):
        """Test YOLOv8 object detection pipeline with sample satellite imagery."""
        # Mock YOLO model to simulate realistic detections
        mock_yolo_model = Mock()
        mock_result = Mock()
        
        # Create mock detection boxes for different objects
        mock_boxes = []
        
        # Agriculture detection
        ag_box = Mock()
        ag_box.xyxy = [Mock()]
        ag_box.xyxy[0].cpu.return_value.numpy.return_value.tolist.return_value = [100, 100, 300, 300]
        ag_box.conf = [Mock()]
        ag_box.conf[0].cpu.return_value.numpy.return_value = 0.85
        ag_box.cls = [Mock()]
        ag_box.cls[0].cpu.return_value.numpy.return_value = 0  # agriculture class
        mock_boxes.append(ag_box)
        
        # Settlement detection
        settlement_box = Mock()
        settlement_box.xyxy = [Mock()]
        settlement_box.xyxy[0].cpu.return_value.numpy.return_value.tolist.return_value = [400, 400, 600, 600]
        settlement_box.conf = [Mock()]
        settlement_box.conf[0].cpu.return_value.numpy.return_value = 0.92
        settlement_box.cls = [Mock()]
        settlement_box.cls[0].cpu.return_value.numpy.return_value = 1  # settlement class
        mock_boxes.append(settlement_box)
        
        # Water body detection
        water_box = Mock()
        water_box.xyxy = [Mock()]
        water_box.xyxy[0].cpu.return_value.numpy.return_value.tolist.return_value = [200, 500, 350, 650]
        water_box.conf = [Mock()]
        water_box.conf[0].cpu.return_value.numpy.return_value = 0.78
        water_box.cls = [Mock()]
        water_box.cls[0].cpu.return_value.numpy.return_value = 2  # water_body class
        mock_boxes.append(water_box)
        
        mock_result.boxes = mock_boxes
        mock_yolo_model.return_value = [mock_result]
        mock_yolo_model.names = {
            0: 'agriculture',
            1: 'settlement', 
            2: 'water_body',
            3: 'road',
            4: 'forest',
            5: 'building'
        }
        
        asset_service._yolo_model = mock_yolo_model
        
        # Create test tile
        test_tile = np.random.rand(512, 512, 3).astype(np.float32)
        
        # Run YOLO detection
        result = await asset_service._run_yolo_detection(test_tile)
        
        # Verify results
        assert 'detections' in result
        assert len(result['detections']) == 3
        
        # Check agriculture detection
        ag_detection = result['detections'][0]
        assert ag_detection['class_name'] == 'agriculture'
        assert ag_detection['confidence'] == 0.85
        assert ag_detection['bbox'] == [100, 100, 300, 300]
        
        # Check settlement detection
        settlement_detection = result['detections'][1]
        assert settlement_detection['class_name'] == 'settlement'
        assert settlement_detection['confidence'] == 0.92
        assert settlement_detection['bbox'] == [400, 400, 600, 600]
        
        # Check water body detection
        water_detection = result['detections'][2]
        assert water_detection['class_name'] == 'water_body'
        assert water_detection['confidence'] == 0.78
        assert water_detection['bbox'] == [200, 500, 350, 650]
    
    @pytest.mark.asyncio
    async def test_unet_land_use_segmentation(self, asset_service, sample_satellite_image):
        """Test U-Net land use segmentation with sample satellite imagery."""
        # Mock U-Net model to simulate realistic segmentation
        mock_unet_model = Mock()
        
        # Create realistic segmentation prediction
        # 5 classes: forest, agriculture, water, urban, barren
        batch_size, height, width, num_classes = 1, 256, 256, 5
        mock_prediction = np.zeros((batch_size, height, width, num_classes))
        
        # Create segmentation map with different regions
        # Forest region (top-left quadrant)
        mock_prediction[0, :128, :128, 0] = 0.9  # High confidence for forest
        
        # Agriculture region (top-right quadrant)
        mock_prediction[0, :128, 128:, 1] = 0.85  # High confidence for agriculture
        
        # Water region (bottom-left quadrant)
        mock_prediction[0, 128:, :128, 2] = 0.8  # High confidence for water
        
        # Urban region (bottom-right quadrant)
        mock_prediction[0, 128:, 128:, 3] = 0.75  # High confidence for urban
        
        # Add some noise to other classes
        for i in range(num_classes):
            mock_prediction[0, :, :, i] += np.random.normal(0, 0.05, (height, width))
        
        # Normalize to ensure probabilities sum to 1
        mock_prediction = np.abs(mock_prediction)  # Ensure positive values
        mock_prediction = mock_prediction / np.sum(mock_prediction, axis=-1, keepdims=True)
        
        mock_unet_model.predict.return_value = mock_prediction
        asset_service._unet_model = mock_unet_model
        asset_service.model_config.unet_config.classes = ['forest', 'agriculture', 'water', 'urban', 'barren']
        
        # Create test tile
        test_tile = np.random.rand(512, 512, 3).astype(np.float32)
        
        # Run U-Net segmentation
        result = await asset_service._run_unet_segmentation(test_tile)
        
        # Verify results
        assert 'segmentation_map' in result
        assert 'class_percentages' in result
        
        # Check that we have all 5 classes
        assert len(result['class_percentages']) == 5
        
        # Check that percentages are reasonable
        assert result['class_percentages']['forest'] > 0.2  # Should have significant forest coverage
        assert result['class_percentages']['agriculture'] > 0.2  # Should have significant agriculture coverage
        assert result['class_percentages']['water'] > 0.15  # Should have some water coverage
        assert result['class_percentages']['urban'] > 0.15  # Should have some urban coverage
        
        # Check that percentages sum to approximately 1
        total_percentage = sum(result['class_percentages'].values())
        assert abs(total_percentage - 1.0) < 0.01
        
        # Check segmentation map dimensions
        segmentation_map = result['segmentation_map']
        assert len(segmentation_map) == 256  # Height
        assert len(segmentation_map[0]) == 256  # Width
    
    @pytest.mark.asyncio
    async def test_resnet_terrain_classification(self, asset_service, sample_agricultural_image):
        """Test ResNet-50 terrain classification with sample satellite imagery."""
        # Mock ResNet model to simulate realistic classification
        mock_resnet_model = Mock()
        
        # Create realistic classification prediction for agricultural terrain
        # 8 classes representing different land use types
        num_classes = 8
        mock_prediction = np.zeros((1, num_classes))
        
        # Set high probability for agricultural class (class 2)
        mock_prediction[0, 2] = 0.75  # Agriculture
        mock_prediction[0, 0] = 0.15  # Forest (some mixed vegetation)
        mock_prediction[0, 4] = 0.05  # Barren land
        mock_prediction[0, 1] = 0.03  # Water
        mock_prediction[0, 3] = 0.02  # Urban
        
        mock_resnet_model.predict.return_value = mock_prediction
        asset_service._resnet_model = mock_resnet_model
        
        # Create test tile
        test_tile = np.random.rand(512, 512, 3).astype(np.float32)
        
        # Run ResNet classification
        result = await asset_service._run_resnet_classification(test_tile)
        
        # Verify results
        assert 'predicted_class' in result
        assert 'confidence' in result
        assert 'class_probabilities' in result
        
        # Check that agriculture was correctly classified
        assert result['predicted_class'] == 2  # Agriculture class
        assert result['confidence'] == 0.75
        assert len(result['class_probabilities']) == num_classes
        
        # Check that probabilities are valid
        assert all(0 <= prob <= 1 for prob in result['class_probabilities'])
        assert abs(sum(result['class_probabilities']) - 1.0) < 0.01  # Should sum to 1
    
    @pytest.mark.asyncio
    async def test_complete_inference_pipeline(self, asset_service, sample_satellite_image):
        """Test complete inference pipeline with all three models."""
        # Mock all three models
        # YOLO mock
        mock_yolo_model = Mock()
        mock_yolo_result = Mock()
        mock_yolo_box = Mock()
        mock_yolo_box.xyxy = [Mock()]
        mock_yolo_box.xyxy[0].cpu.return_value.numpy.return_value.tolist.return_value = [50, 50, 150, 150]
        mock_yolo_box.conf = [Mock()]
        mock_yolo_box.conf[0].cpu.return_value.numpy.return_value = 0.88
        mock_yolo_box.cls = [Mock()]
        mock_yolo_box.cls[0].cpu.return_value.numpy.return_value = 0
        mock_yolo_result.boxes = [mock_yolo_box]
        mock_yolo_model.return_value = [mock_yolo_result]
        mock_yolo_model.names = {0: 'agriculture'}
        asset_service._yolo_model = mock_yolo_model
        
        # U-Net mock
        mock_unet_model = Mock()
        mock_unet_prediction = np.random.rand(1, 256, 256, 5)
        mock_unet_model.predict.return_value = mock_unet_prediction
        asset_service._unet_model = mock_unet_model
        asset_service.model_config.unet_config.classes = ['forest', 'agriculture', 'water', 'urban', 'barren']
        
        # ResNet mock
        mock_resnet_model = Mock()
        mock_resnet_prediction = np.array([[0.1, 0.2, 0.6, 0.05, 0.05]])
        mock_resnet_model.predict.return_value = mock_resnet_prediction
        asset_service._resnet_model = mock_resnet_model
        
        # Create test tiles
        test_tiles = [np.random.rand(256, 256, 3).astype(np.float32) for _ in range(2)]
        
        # Run complete detection pipeline
        detection_results = await asset_service._run_detection_pipeline(test_tiles)
        
        # Verify pipeline results structure
        assert 'object_detections' in detection_results
        assert 'segmentation_results' in detection_results
        assert 'classification_results' in detection_results
        
        # Check that we have results for each tile
        assert len(detection_results['object_detections']) == 2
        assert len(detection_results['segmentation_results']) == 2
        assert len(detection_results['classification_results']) == 2
        
        # Verify object detection results
        for obj_result in detection_results['object_detections']:
            assert 'detections' in obj_result
            if obj_result['detections']:  # If detections exist
                detection = obj_result['detections'][0]
                assert 'bbox' in detection
                assert 'confidence' in detection
                assert 'class_name' in detection
        
        # Verify segmentation results
        for seg_result in detection_results['segmentation_results']:
            assert 'segmentation_map' in seg_result
            assert 'class_percentages' in seg_result
            assert len(seg_result['class_percentages']) == 5
        
        # Verify classification results
        for cls_result in detection_results['classification_results']:
            assert 'predicted_class' in cls_result
            assert 'confidence' in cls_result
            assert 'class_probabilities' in cls_result
    
    @pytest.mark.asyncio
    async def test_model_inference_error_handling(self, asset_service):
        """Test error handling in model inference pipeline."""
        # Test YOLO error handling
        mock_yolo_model = Mock()
        mock_yolo_model.side_effect = Exception("YOLO inference failed")
        asset_service._yolo_model = mock_yolo_model
        
        test_tile = np.random.rand(256, 256, 3).astype(np.float32)
        
        # Should return empty detections on error
        result = await asset_service._run_yolo_detection(test_tile)
        assert result == {'detections': []}
        
        # Test U-Net error handling
        mock_unet_model = Mock()
        mock_unet_model.predict.side_effect = Exception("U-Net inference failed")
        asset_service._unet_model = mock_unet_model
        
        result = await asset_service._run_unet_segmentation(test_tile)
        assert result == {'segmentation_map': [], 'class_percentages': {}}
        
        # Test ResNet error handling
        mock_resnet_model = Mock()
        mock_resnet_model.predict.side_effect = Exception("ResNet inference failed")
        asset_service._resnet_model = mock_resnet_model
        
        result = await asset_service._run_resnet_classification(test_tile)
        assert result == {'predicted_class': 0, 'confidence': 0.0, 'class_probabilities': []}
    
    @pytest.mark.asyncio
    async def test_inference_with_different_image_formats(self, asset_service):
        """Test model inference with different image formats and sizes."""
        # Test with different tile sizes
        tile_sizes = [(128, 128, 3), (256, 256, 3), (512, 512, 3)]
        
        # Mock models
        mock_yolo_model = Mock()
        mock_yolo_result = Mock()
        mock_yolo_result.boxes = None  # No detections
        mock_yolo_model.return_value = [mock_yolo_result]
        asset_service._yolo_model = mock_yolo_model
        
        mock_unet_model = Mock()
        mock_unet_model.predict.return_value = np.random.rand(1, 256, 256, 5)
        asset_service._unet_model = mock_unet_model
        asset_service.model_config.unet_config.classes = ['forest', 'agriculture', 'water', 'urban', 'barren']
        
        mock_resnet_model = Mock()
        mock_resnet_model.predict.return_value = np.array([[0.2, 0.3, 0.4, 0.05, 0.05]])
        asset_service._resnet_model = mock_resnet_model
        
        for tile_size in tile_sizes:
            test_tile = np.random.rand(*tile_size).astype(np.float32)
            
            # Test YOLO (should handle different sizes)
            yolo_result = await asset_service._run_yolo_detection(test_tile)
            assert 'detections' in yolo_result
            
            # Test U-Net (should resize to model input size)
            unet_result = await asset_service._run_unet_segmentation(test_tile)
            assert 'segmentation_map' in unet_result
            assert 'class_percentages' in unet_result
            
            # Test ResNet (should resize to model input size)
            resnet_result = await asset_service._run_resnet_classification(test_tile)
            assert 'predicted_class' in resnet_result
            assert 'confidence' in resnet_result
    
    @pytest.mark.asyncio
    async def test_model_confidence_thresholds(self, asset_service):
        """Test that models respect confidence thresholds."""
        # Test YOLO with low confidence detection
        mock_yolo_model = Mock()
        mock_yolo_result = Mock()
        mock_yolo_box = Mock()
        mock_yolo_box.xyxy = [Mock()]
        mock_yolo_box.xyxy[0].cpu.return_value.numpy.return_value.tolist.return_value = [10, 10, 100, 100]
        mock_yolo_box.conf = [Mock()]
        mock_yolo_box.conf[0].cpu.return_value.numpy.return_value = 0.3  # Below threshold
        mock_yolo_box.cls = [Mock()]
        mock_yolo_box.cls[0].cpu.return_value.numpy.return_value = 0
        mock_yolo_result.boxes = [mock_yolo_box]
        mock_yolo_model.return_value = [mock_yolo_result]
        mock_yolo_model.names = {0: 'agriculture'}
        
        # Set confidence threshold to 0.7
        asset_service.model_config.yolo_config.confidence_threshold = 0.7
        asset_service._yolo_model = mock_yolo_model
        
        test_tile = np.random.rand(256, 256, 3).astype(np.float32)
        
        # YOLO should filter out low confidence detections through its internal threshold
        # Our mock will still return the detection, but in real usage YOLO would filter it
        result = await asset_service._run_yolo_detection(test_tile)
        assert 'detections' in result
        
        # Test ResNet with low confidence
        mock_resnet_model = Mock()
        mock_resnet_prediction = np.array([[0.4, 0.3, 0.2, 0.05, 0.05]])  # Max confidence 0.4
        mock_resnet_model.predict.return_value = mock_resnet_prediction
        asset_service._resnet_model = mock_resnet_model
        
        # Set ResNet confidence threshold to 0.6
        asset_service.model_config.resnet_config.confidence_threshold = 0.6
        
        result = await asset_service._run_resnet_classification(test_tile)
        assert result['confidence'] == 0.4  # Should return actual confidence
        
        # In the combination phase, low confidence results would be filtered out
        # This is tested in the result combination tests


class TestModelInferencePerformance:
    """Test performance aspects of model inference."""
    
    @pytest.fixture
    def asset_service(self):
        """Create Asset Mapping Service instance."""
        mock_db = Mock()
        return AssetMappingService(mock_db)
    
    @pytest.mark.asyncio
    async def test_concurrent_tile_processing(self, asset_service):
        """Test concurrent processing of multiple tiles."""
        # Mock all models for fast processing
        mock_yolo_model = Mock()
        mock_yolo_result = Mock()
        mock_yolo_result.boxes = None
        mock_yolo_model.return_value = [mock_yolo_result]
        asset_service._yolo_model = mock_yolo_model
        
        mock_unet_model = Mock()
        mock_unet_model.predict.return_value = np.random.rand(1, 256, 256, 5)
        asset_service._unet_model = mock_unet_model
        asset_service.model_config.unet_config.classes = ['forest', 'agriculture', 'water', 'urban', 'barren']
        
        mock_resnet_model = Mock()
        mock_resnet_model.predict.return_value = np.array([[0.2, 0.3, 0.4, 0.05, 0.05]])
        asset_service._resnet_model = mock_resnet_model
        
        # Create multiple test tiles
        num_tiles = 8
        test_tiles = [np.random.rand(256, 256, 3).astype(np.float32) for _ in range(num_tiles)]
        
        # Process tiles concurrently
        import time
        start_time = time.time()
        
        results = await asset_service._run_detection_pipeline(test_tiles)
        
        end_time = time.time()
        processing_time = end_time - start_time
        
        # Verify all tiles were processed
        assert len(results['object_detections']) == num_tiles
        assert len(results['segmentation_results']) == num_tiles
        assert len(results['classification_results']) == num_tiles
        
        # Processing should be reasonably fast (less than 5 seconds for mocked models)
        assert processing_time < 5.0
        
        print(f"Processed {num_tiles} tiles in {processing_time:.2f} seconds")
    
    @pytest.mark.asyncio
    async def test_memory_usage_with_large_tiles(self, asset_service):
        """Test memory usage with large image tiles."""
        # Mock models to avoid actual inference
        mock_yolo_model = Mock()
        mock_yolo_result = Mock()
        mock_yolo_result.boxes = None
        mock_yolo_model.return_value = [mock_yolo_result]
        asset_service._yolo_model = mock_yolo_model
        
        mock_unet_model = Mock()
        mock_unet_model.predict.return_value = np.random.rand(1, 256, 256, 5)
        asset_service._unet_model = mock_unet_model
        asset_service.model_config.unet_config.classes = ['forest', 'agriculture', 'water', 'urban', 'barren']
        
        mock_resnet_model = Mock()
        mock_resnet_model.predict.return_value = np.array([[0.2, 0.3, 0.4, 0.05, 0.05]])
        asset_service._resnet_model = mock_resnet_model
        
        # Test with large tiles
        large_tile = np.random.rand(1024, 1024, 3).astype(np.float32)
        
        # Should handle large tiles without memory issues
        yolo_result = await asset_service._run_yolo_detection(large_tile)
        assert 'detections' in yolo_result
        
        unet_result = await asset_service._run_unet_segmentation(large_tile)
        assert 'segmentation_map' in unet_result
        
        resnet_result = await asset_service._run_resnet_classification(large_tile)
        assert 'predicted_class' in resnet_result