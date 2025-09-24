"""
Simple test for result processing and confidence scoring system.
"""

import numpy as np
from unittest.mock import Mock
from app.services.asset_mapping_service import AssetMappingService
from app.models.detected_asset import AssetType


def test_result_combination():
    """Test result combination from multiple CV models."""
    print("Testing result combination from multiple CV models...")
    
    # Create service with mock database
    mock_db = Mock()
    service = AssetMappingService(mock_db)
    
    # Create sample detection results
    detection_results = {
        'object_detections': [
            {
                'detections': [
                    {
                        'bbox': [100, 100, 200, 200],
                        'confidence': 0.85,
                        'class_name': 'agriculture',
                        'class_id': 0
                    },
                    {
                        'bbox': [300, 300, 400, 400],
                        'confidence': 0.92,
                        'class_name': 'settlement',
                        'class_id': 1
                    }
                ]
            }
        ],
        'segmentation_results': [
            {
                'class_percentages': {
                    'forest': 0.45,
                    'agriculture': 0.35,
                    'water': 0.15,
                    'urban': 0.03,
                    'barren': 0.02
                }
            }
        ],
        'classification_results': [
            {
                'predicted_class': 0,  # Forest
                'confidence': 0.82,
                'class_probabilities': [0.82, 0.10, 0.05, 0.02, 0.01]
            }
        ]
    }
    
    # Combine results
    combined_results = service._combine_model_outputs(detection_results)
    
    print(f"Combined {len(combined_results)} results from all models")
    
    # Verify we have results from all three models
    yolo_results = [r for r in combined_results if r['source_model'] == 'yolov8']
    unet_results = [r for r in combined_results if r['source_model'] == 'unet']
    resnet_results = [r for r in combined_results if r['source_model'] == 'resnet50']
    
    print(f"YOLO results: {len(yolo_results)}")
    print(f"U-Net results: {len(unet_results)}")
    print(f"ResNet results: {len(resnet_results)}")
    
    assert len(yolo_results) == 2  # 2 YOLO detections
    assert len(unet_results) >= 3  # At least 3 significant segments (>10%)
    assert len(resnet_results) == 1  # 1 ResNet classification (>50% confidence)
    
    # Check result structure
    for result in combined_results:
        assert 'asset_type' in result
        assert 'confidence_score' in result
        assert 'source_model' in result
        assert 'detection_method' in result
        assert 'metadata' in result
    
    print("✓ Result combination test passed!")


def test_confidence_scoring():
    """Test confidence scoring and summary calculation."""
    print("Testing confidence scoring and summary calculation...")
    
    # Create service with mock database
    mock_db = Mock()
    service = AssetMappingService(mock_db)
    
    # Test with sample assets
    assets = [
        {'confidence_score': 0.95},
        {'confidence_score': 0.87},
        {'confidence_score': 0.72},
        {'confidence_score': 0.89},
        {'confidence_score': 0.65}
    ]
    
    summary = service._calculate_confidence_summary(assets)
    
    print(f"Confidence summary: {summary}")
    
    # Verify summary statistics
    assert abs(summary['mean_confidence'] - 0.816) < 0.001
    assert summary['min_confidence'] == 0.65
    assert summary['max_confidence'] == 0.95
    assert summary['total_detections'] == 5
    assert 'std_confidence' in summary
    
    # Test with empty assets
    empty_summary = service._calculate_confidence_summary([])
    assert empty_summary['mean_confidence'] == 0.0
    assert empty_summary['total_detections'] == 0
    
    print("✓ Confidence scoring test passed!")


def test_asset_type_mapping():
    """Test asset type mapping consistency across models."""
    print("Testing asset type mapping consistency...")
    
    # Create service with mock database
    mock_db = Mock()
    service = AssetMappingService(mock_db)
    
    # Test YOLO mappings
    yolo_tests = [
        ('agriculture', AssetType.AGRICULTURE),
        ('settlement', AssetType.SETTLEMENT),
        ('water_body', AssetType.WATER_BODY),
        ('forest', AssetType.FOREST),
        ('road', AssetType.INFRASTRUCTURE),
        ('building', AssetType.SETTLEMENT)
    ]
    
    for yolo_class, expected_type in yolo_tests:
        mapped_type = service._map_yolo_class_to_asset_type(yolo_class)
        assert mapped_type == expected_type
        print(f"YOLO: {yolo_class} -> {mapped_type}")
    
    # Test U-Net mappings
    unet_tests = [
        ('forest', AssetType.FOREST),
        ('agriculture', AssetType.AGRICULTURE),
        ('water', AssetType.WATER_BODY),
        ('urban', AssetType.SETTLEMENT),
        ('barren', AssetType.INFRASTRUCTURE)
    ]
    
    for unet_class, expected_type in unet_tests:
        mapped_type = service._map_unet_class_to_asset_type(unet_class)
        assert mapped_type == expected_type
        print(f"U-Net: {unet_class} -> {mapped_type}")
    
    # Test ResNet mappings
    resnet_tests = [
        (0, AssetType.FOREST),
        (2, AssetType.AGRICULTURE),
        (4, AssetType.WATER_BODY),
        (6, AssetType.SETTLEMENT)
    ]
    
    for class_id, expected_type in resnet_tests:
        mapped_type = service._map_resnet_class_to_asset_type(class_id)
        assert mapped_type == expected_type
        print(f"ResNet: {class_id} -> {mapped_type}")
    
    print("✓ Asset type mapping test passed!")


def test_confidence_filtering():
    """Test filtering of low-confidence results."""
    print("Testing confidence-based filtering...")
    
    # Create service with mock database
    mock_db = Mock()
    service = AssetMappingService(mock_db)
    
    # Create results with mixed confidence levels
    detection_results = {
        'object_detections': [
            {
                'detections': [
                    {
                        'bbox': [100, 100, 200, 200],
                        'confidence': 0.95,  # High confidence
                        'class_name': 'agriculture',
                        'class_id': 0
                    },
                    {
                        'bbox': [300, 300, 400, 400],
                        'confidence': 0.45,  # Low confidence (but YOLO includes all)
                        'class_name': 'settlement',
                        'class_id': 1
                    }
                ]
            }
        ],
        'segmentation_results': [
            {
                'class_percentages': {
                    'agriculture': 0.85,  # High percentage - should be included
                    'forest': 0.08,       # Low percentage - should be filtered
                    'water': 0.04,        # Very low percentage - should be filtered
                    'urban': 0.02,        # Very low percentage - should be filtered
                    'barren': 0.01        # Very low percentage - should be filtered
                }
            }
        ],
        'classification_results': [
            {
                'predicted_class': 1,
                'confidence': 0.75,  # Above threshold - should be included
                'class_probabilities': [0.15, 0.75, 0.05, 0.03, 0.02]
            },
            {
                'predicted_class': 2,
                'confidence': 0.35,  # Below threshold - should be filtered
                'class_probabilities': [0.30, 0.25, 0.35, 0.05, 0.05]
            }
        ]
    }
    
    combined_results = service._combine_model_outputs(detection_results)
    
    # Check filtering results
    yolo_results = [r for r in combined_results if r['source_model'] == 'yolov8']
    unet_results = [r for r in combined_results if r['source_model'] == 'unet']
    resnet_results = [r for r in combined_results if r['source_model'] == 'resnet50']
    
    print(f"After filtering - YOLO: {len(yolo_results)}, U-Net: {len(unet_results)}, ResNet: {len(resnet_results)}")
    
    # YOLO should include both (YOLO handles its own filtering)
    assert len(yolo_results) == 2
    
    # U-Net should only include agriculture (>10% threshold)
    assert len(unet_results) == 1
    assert unet_results[0]['metadata']['segmentation_class'] == 'agriculture'
    
    # ResNet should only include first classification (>50% threshold)
    assert len(resnet_results) == 1
    assert resnet_results[0]['confidence_score'] == 0.75
    
    print("✓ Confidence filtering test passed!")


def test_metadata_preservation():
    """Test that metadata is properly preserved."""
    print("Testing metadata preservation...")
    
    # Create service with mock database
    mock_db = Mock()
    service = AssetMappingService(mock_db)
    
    detection_results = {
        'object_detections': [
            {
                'detections': [
                    {
                        'bbox': [100, 100, 200, 200],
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
                    'agriculture': 0.75,
                    'forest': 0.20,
                    'water': 0.05
                }
            }
        ],
        'classification_results': [
            {
                'predicted_class': 2,
                'confidence': 0.80,
                'class_probabilities': [0.10, 0.05, 0.80, 0.03, 0.02]
            }
        ]
    }
    
    combined_results = service._combine_model_outputs(detection_results)
    
    # Check metadata for each model type
    for result in combined_results:
        print(f"Result from {result['source_model']}: {result['metadata']}")
        
        assert 'source_model' in result
        assert 'detection_method' in result
        assert 'metadata' in result
        
        if result['source_model'] == 'yolov8':
            assert 'yolo_class' in result['metadata']
            assert 'yolo_class_id' in result['metadata']
            assert 'bbox' in result
            
        elif result['source_model'] == 'unet':
            assert 'segmentation_class' in result['metadata']
            assert 'coverage_percentage' in result['metadata']
            
        elif result['source_model'] == 'resnet50':
            assert 'classification_class' in result['metadata']
            assert 'class_probabilities' in result['metadata']
    
    print("✓ Metadata preservation test passed!")


def main():
    """Run all result processing tests."""
    print("Starting result processing and confidence scoring tests...\n")
    
    try:
        test_result_combination()
        print()
        
        test_confidence_scoring()
        print()
        
        test_asset_type_mapping()
        print()
        
        test_confidence_filtering()
        print()
        
        test_metadata_preservation()
        print()
        
        print("🎉 All result processing and confidence scoring tests passed!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()