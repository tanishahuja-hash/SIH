"""
Simple test for computer vision model inference pipeline.
"""

import asyncio
import numpy as np
from unittest.mock import Mock
from app.services.asset_mapping_service import AssetMappingService


async def test_yolo_detection():
    """Test YOLO detection pipeline."""
    print("Testing YOLO detection pipeline...")
    
    # Create service with mock database
    mock_db = Mock()
    service = AssetMappingService(mock_db)
    
    # Mock YOLO model
    mock_yolo_model = Mock()
    mock_result = Mock()
    mock_box = Mock()
    
    # Setup mock box
    mock_box.xyxy = [Mock()]
    mock_box.xyxy[0].cpu.return_value.numpy.return_value.tolist.return_value = [100, 100, 300, 300]
    mock_box.conf = [Mock()]
    mock_box.conf[0].cpu.return_value.numpy.return_value = 0.85
    mock_box.cls = [Mock()]
    mock_box.cls[0].cpu.return_value.numpy.return_value = 0
    
    mock_result.boxes = [mock_box]
    mock_yolo_model.return_value = [mock_result]
    mock_yolo_model.names = {0: 'agriculture', 1: 'settlement', 2: 'water_body'}
    
    service._yolo_model = mock_yolo_model
    
    # Create test tile
    test_tile = np.random.rand(512, 512, 3).astype(np.float32)
    
    # Run detection
    result = await service._run_yolo_detection(test_tile)
    
    print(f"YOLO result: {result}")
    assert 'detections' in result
    assert len(result['detections']) == 1
    assert result['detections'][0]['class_name'] == 'agriculture'
    assert result['detections'][0]['confidence'] == 0.85
    
    print("✓ YOLO detection test passed!")


async def test_unet_segmentation():
    """Test U-Net segmentation pipeline."""
    print("Testing U-Net segmentation pipeline...")
    
    # Create service with mock database
    mock_db = Mock()
    service = AssetMappingService(mock_db)
    
    # Mock U-Net model
    mock_unet_model = Mock()
    mock_prediction = np.random.rand(1, 256, 256, 5)
    mock_unet_model.predict.return_value = mock_prediction
    
    service._unet_model = mock_unet_model
    service.model_config.unet_config.classes = ['forest', 'agriculture', 'water', 'urban', 'barren']
    
    # Create test tile
    test_tile = np.random.rand(512, 512, 3).astype(np.float32)
    
    # Run segmentation
    result = await service._run_unet_segmentation(test_tile)
    
    print(f"U-Net result keys: {result.keys()}")
    assert 'segmentation_map' in result
    assert 'class_percentages' in result
    assert len(result['class_percentages']) == 5
    
    # Check percentages sum to approximately 1
    total = sum(result['class_percentages'].values())
    assert abs(total - 1.0) < 0.01
    
    print("✓ U-Net segmentation test passed!")


async def test_resnet_classification():
    """Test ResNet classification pipeline."""
    print("Testing ResNet classification pipeline...")
    
    # Create service with mock database
    mock_db = Mock()
    service = AssetMappingService(mock_db)
    
    # Mock ResNet model
    mock_resnet_model = Mock()
    mock_prediction = np.array([[0.1, 0.2, 0.6, 0.05, 0.05]])
    mock_resnet_model.predict.return_value = mock_prediction
    
    service._resnet_model = mock_resnet_model
    
    # Create test tile
    test_tile = np.random.rand(512, 512, 3).astype(np.float32)
    
    # Run classification
    result = await service._run_resnet_classification(test_tile)
    
    print(f"ResNet result: {result}")
    assert 'predicted_class' in result
    assert 'confidence' in result
    assert 'class_probabilities' in result
    
    assert result['predicted_class'] == 2  # Highest probability class
    assert result['confidence'] == 0.6
    assert len(result['class_probabilities']) == 5
    
    print("✓ ResNet classification test passed!")


async def test_complete_pipeline():
    """Test complete inference pipeline."""
    print("Testing complete inference pipeline...")
    
    # Create service with mock database
    mock_db = Mock()
    service = AssetMappingService(mock_db)
    
    # Mock all models
    # YOLO
    mock_yolo_model = Mock()
    mock_yolo_result = Mock()
    mock_yolo_result.boxes = None  # No detections
    mock_yolo_model.return_value = [mock_yolo_result]
    service._yolo_model = mock_yolo_model
    
    # U-Net
    mock_unet_model = Mock()
    mock_unet_model.predict.return_value = np.random.rand(1, 256, 256, 5)
    service._unet_model = mock_unet_model
    service.model_config.unet_config.classes = ['forest', 'agriculture', 'water', 'urban', 'barren']
    
    # ResNet
    mock_resnet_model = Mock()
    mock_resnet_model.predict.return_value = np.array([[0.2, 0.3, 0.4, 0.05, 0.05]])
    service._resnet_model = mock_resnet_model
    
    # Create test tiles
    test_tiles = [np.random.rand(256, 256, 3).astype(np.float32) for _ in range(2)]
    
    # Run complete pipeline
    results = await service._run_detection_pipeline(test_tiles)
    
    print(f"Pipeline result keys: {results.keys()}")
    assert 'object_detections' in results
    assert 'segmentation_results' in results
    assert 'classification_results' in results
    
    assert len(results['object_detections']) == 2
    assert len(results['segmentation_results']) == 2
    assert len(results['classification_results']) == 2
    
    print("✓ Complete pipeline test passed!")


async def main():
    """Run all tests."""
    print("Starting computer vision model inference tests...\n")
    
    try:
        await test_yolo_detection()
        print()
        
        await test_unet_segmentation()
        print()
        
        await test_resnet_classification()
        print()
        
        await test_complete_pipeline()
        print()
        
        print("🎉 All computer vision model inference tests passed!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())