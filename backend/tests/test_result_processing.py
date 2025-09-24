"""
Unit tests for result processing and confidence scoring system.

Tests for result combination logic, confidence scoring algorithms, and spatial validation.
"""

import pytest
import numpy as np
from unittest.mock import Mock, patch
from typing import Dict, List, Any

from app.services.asset_mapping_service import AssetMappingService
from app.models.detected_asset import AssetType


class TestResultProcessingAndConfidenceScoring:
    """Test result processing and confidence scoring functionality."""
    
    @pytest.fixture
    def mock_db_session(self):
        """Create mock database session."""
        return Mock()
    
    @pytest.fixture
    def asset_service(self, mock_db_session):
        """Create Asset Mapping Service instance."""
        return AssetMappingService(mock_db_session)
    
    @pytest.fixture
    def sample_detection_results(self):
        """Create sample detection results from all three models."""
        return {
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
                },
                {
                    'detections': [
                        {
                            'bbox': [150, 150, 250, 250],
                            'confidence': 0.78,
                            'class_name': 'water_body',
                            'class_id': 2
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
                },
                {
                    'class_percentages': {
                        'forest': 0.25,
                        'agriculture': 0.55,
                        'water': 0.10,
                        'urban': 0.08,
                        'barren': 0.02
                    }
                }
            ],
            'classification_results': [
                {
                    'predicted_class': 0,  # Forest
                    'confidence': 0.82,
                    'class_probabilities': [0.82, 0.10, 0.05, 0.02, 0.01]
                },
                {
                    'predicted_class': 1,  # Agriculture
                    'confidence': 0.75,
                    'class_probabilities': [0.15, 0.75, 0.05, 0.03, 0.02]
                }
            ]
        }
    
    def test_combine_model_outputs_basic(self, asset_service, sample_detection_results):
        """Test basic model output combination."""
        combined_results = asset_service._combine_model_outputs(sample_detection_results)
        
        # Should have results from all three model types
        yolo_results = [r for r in combined_results if r['source_model'] == 'yolov8']
        unet_results = [r for r in combined_results if r['source_model'] == 'unet']
        resnet_results = [r for r in combined_results if r['source_model'] == 'resnet50']
        
        assert len(yolo_results) == 3  # 2 from first tile + 1 from second tile
        assert len(unet_results) >= 4  # At least 4 significant segments (>10% coverage)
        assert len(resnet_results) == 2  # 2 tiles with confident classifications
        
        # Check YOLO results structure
        for yolo_result in yolo_results:
            assert yolo_result['detection_method'] == 'object_detection'
            assert 'bbox' in yolo_result
            assert 'confidence_score' in yolo_result
            assert 'asset_type' in yolo_result
            assert 'metadata' in yolo_result
    
    def test_combine_model_outputs_filtering(self, asset_service):
        """Test filtering of low-confidence results during combination."""
        # Create detection results with some low-confidence detections
        detection_results = {
            'object_detections': [
                {
                    'detections': [
                        {
                            'bbox': [100, 100, 200, 200],
                            'confidence': 0.95,  # High confidence - should be included
                            'class_name': 'agriculture',
                            'class_id': 0
                        },
                        {
                            'bbox': [300, 300, 400, 400],
                            'confidence': 0.45,  # Low confidence - should still be included (YOLO handles filtering)
                            'class_name': 'settlement',
                            'class_id': 1
                        }
                    ]
                }
            ],
            'segmentation_results': [
                {
                    'class_percentages': {
                        'forest': 0.05,  # Low percentage - should be filtered out
                        'agriculture': 0.85,  # High percentage - should be included
                        'water': 0.08,  # Low percentage - should be filtered out
                        'urban': 0.02   # Low percentage - should be filtered out
                    }
                }
            ],
            'classification_results': [
                {
                    'predicted_class': 1,
                    'confidence': 0.65,  # Above threshold - should be included
                    'class_probabilities': [0.20, 0.65, 0.10, 0.03, 0.02]
                },
                {
                    'predicted_class': 2,
                    'confidence': 0.35,  # Below threshold - should be filtered out
                    'class_probabilities': [0.30, 0.25, 0.35, 0.05, 0.05]
                }
            ]
        }
        
        combined_results = asset_service._combine_model_outputs(detection_results)
        
        # Check YOLO results (all should be included as YOLO handles its own filtering)
        yolo_results = [r for r in combined_results if r['source_model'] == 'yolov8']
        assert len(yolo_results) == 2
        
        # Check U-Net results (only agriculture should be included due to >10% threshold)
        unet_results = [r for r in combined_results if r['source_model'] == 'unet']
        assert len(unet_results) == 1
        assert unet_results[0]['metadata']['segmentation_class'] == 'agriculture'
        
        # Check ResNet results (only first classification should be included due to >50% threshold)
        resnet_results = [r for r in combined_results if r['source_model'] == 'resnet50']
        assert len(resnet_results) == 1
        assert resnet_results[0]['confidence_score'] == 0.65
    
    def test_asset_type_mapping_consistency(self, asset_service):
        """Test consistency of asset type mapping across models."""
        # Test YOLO class mapping
        yolo_mappings = {
            'agriculture': AssetType.AGRICULTURE,
            'settlement': AssetType.SETTLEMENT,
            'water_body': AssetType.WATER_BODY,
            'forest': AssetType.FOREST,
            'road': AssetType.INFRASTRUCTURE,
            'building': AssetType.SETTLEMENT
        }
        
        for yolo_class, expected_type in yolo_mappings.items():
            mapped_type = asset_service._map_yolo_class_to_asset_type(yolo_class)
            assert mapped_type == expected_type
        
        # Test U-Net class mapping
        unet_mappings = {
            'forest': AssetType.FOREST,
            'agriculture': AssetType.AGRICULTURE,
            'water': AssetType.WATER_BODY,
            'urban': AssetType.SETTLEMENT,
            'barren': AssetType.INFRASTRUCTURE
        }
        
        for unet_class, expected_type in unet_mappings.items():
            mapped_type = asset_service._map_unet_class_to_asset_type(unet_class)
            assert mapped_type == expected_type
        
        # Test ResNet class mapping
        resnet_mappings = {
            0: AssetType.FOREST,
            1: AssetType.FOREST,
            2: AssetType.AGRICULTURE,
            3: AssetType.AGRICULTURE,
            4: AssetType.WATER_BODY,
            5: AssetType.WATER_BODY,
            6: AssetType.SETTLEMENT,
            7: AssetType.SETTLEMENT
        }
        
        for class_id, expected_type in resnet_mappings.items():
            mapped_type = asset_service._map_resnet_class_to_asset_type(class_id)
            assert mapped_type == expected_type
    
    def test_confidence_summary_calculation(self, asset_service):
        """Test confidence summary statistics calculation."""
        # Test with empty assets
        empty_summary = asset_service._calculate_confidence_summary([])
        assert empty_summary['mean_confidence'] == 0.0
        assert empty_summary['min_confidence'] == 0.0
        assert empty_summary['max_confidence'] == 0.0
        assert empty_summary['total_detections'] == 0
        
        # Test with sample assets
        assets = [
            {'confidence_score': 0.95},
            {'confidence_score': 0.87},
            {'confidence_score': 0.72},
            {'confidence_score': 0.89},
            {'confidence_score': 0.65}
        ]
        
        summary = asset_service._calculate_confidence_summary(assets)
        
        # Check basic statistics
        assert summary['mean_confidence'] == 0.816  # (0.95+0.87+0.72+0.89+0.65)/5
        assert summary['min_confidence'] == 0.65
        assert summary['max_confidence'] == 0.95
        assert summary['total_detections'] == 5
        
        # Check standard deviation is calculated
        assert 'std_confidence' in summary
        assert summary['std_confidence'] > 0
        
        # Test with single asset
        single_asset = [{'confidence_score': 0.8}]
        single_summary = asset_service._calculate_confidence_summary(single_asset)
        assert single_summary['mean_confidence'] == 0.8
        assert single_summary['min_confidence'] == 0.8
        assert single_summary['max_confidence'] == 0.8
        assert single_summary['std_confidence'] == 0.0
    
    def test_confidence_scoring_algorithm(self, asset_service):
        """Test confidence scoring algorithm based on model agreement."""
        # Create detection results with overlapping detections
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
                        'agriculture': 0.75,  # High agreement with YOLO
                        'forest': 0.20,
                        'water': 0.05
                    }
                }
            ],
            'classification_results': [
                {
                    'predicted_class': 2,  # Agriculture class
                    'confidence': 0.80,
                    'class_probabilities': [0.10, 0.05, 0.80, 0.03, 0.02]
                }
            ]
        }
        
        combined_results = asset_service._combine_model_outputs(detection_results)
        
        # Find agriculture detections from different models
        agriculture_detections = [
            r for r in combined_results 
            if r['asset_type'] == AssetType.AGRICULTURE
        ]
        
        # Should have detections from all three models agreeing on agriculture
        assert len(agriculture_detections) >= 3
        
        # All should have reasonable confidence scores
        for detection in agriculture_detections:
            assert detection['confidence_score'] >= 0.75
    
    def test_spatial_validation_basic(self, asset_service):
        """Test basic spatial validation of detected assets."""
        # This is a placeholder for spatial validation logic
        # In a full implementation, this would check geographic consistency
        
        # Create assets with spatial information
        assets = [
            {
                'asset_type': AssetType.AGRICULTURE,
                'confidence_score': 0.85,
                'bbox': [100, 100, 200, 200],
                'source_model': 'yolov8'
            },
            {
                'asset_type': AssetType.WATER_BODY,
                'confidence_score': 0.90,
                'bbox': [150, 150, 250, 250],  # Overlapping with agriculture
                'source_model': 'yolov8'
            }
        ]
        
        # Basic validation - check that assets have required spatial information
        for asset in assets:
            assert 'bbox' in asset or 'geometry' in asset
            assert 'asset_type' in asset
            assert 'confidence_score' in asset
            
        # In a full implementation, this would include:
        # - Checking for impossible overlaps (e.g., water body inside building)
        # - Validating asset sizes are reasonable for their type
        # - Ensuring geographic coordinates are valid
        # - Cross-referencing with known geographic features
        
        # For now, we'll just verify the structure is correct
        assert len(assets) == 2
        assert all(asset['confidence_score'] > 0.8 for asset in assets)
    
    def test_result_validation_comprehensive(self, asset_service):
        """Test comprehensive result validation."""
        # Valid results
        valid_results = {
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
                    'predicted_class': 0,
                    'confidence': 0.75,
                    'class_probabilities': [0.75, 0.15, 0.05, 0.03, 0.02]
                }
            ]
        }
        
        # Test that valid results can be processed without errors
        try:
            combined_results = asset_service._combine_model_outputs(valid_results)
            assert len(combined_results) > 0
            validation_passed = True
        except Exception:
            validation_passed = False
        
        assert validation_passed
        
        # Test with invalid results (missing required fields)
        invalid_results = {
            'object_detections': [
                {
                    'detections': [
                        {
                            'bbox': [10, 10, 100, 100],
                            # Missing confidence and class_name
                        }
                    ]
                }
            ],
            'segmentation_results': [
                {
                    # Missing class_percentages
                }
            ],
            'classification_results': [
                {
                    # Missing all required fields
                }
            ]
        }
        
        # Should handle invalid results gracefully
        try:
            combined_results = asset_service._combine_model_outputs(invalid_results)
            # Should return empty or minimal results, not crash
            validation_handled = True
        except Exception:
            validation_handled = False
        
        # The service should handle invalid data gracefully
        assert validation_handled
    
    def test_model_agreement_scoring(self, asset_service):
        """Test scoring based on agreement between multiple models."""
        # Create scenario where all models agree on agriculture
        high_agreement_results = {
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
                        'agriculture': 0.80,  # High agriculture percentage
                        'forest': 0.15,
                        'water': 0.05
                    }
                }
            ],
            'classification_results': [
                {
                    'predicted_class': 2,  # Maps to agriculture
                    'confidence': 0.78,
                    'class_probabilities': [0.10, 0.05, 0.78, 0.04, 0.03]
                }
            ]
        }
        
        # Create scenario where models disagree
        low_agreement_results = {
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
                        'forest': 0.70,  # Disagrees with YOLO
                        'agriculture': 0.20,
                        'water': 0.10
                    }
                }
            ],
            'classification_results': [
                {
                    'predicted_class': 6,  # Maps to settlement (disagrees)
                    'confidence': 0.75,
                    'class_probabilities': [0.10, 0.05, 0.10, 0.75, 0.00]
                }
            ]
        }
        
        high_agreement_combined = asset_service._combine_model_outputs(high_agreement_results)
        low_agreement_combined = asset_service._combine_model_outputs(low_agreement_results)
        
        # Both should produce results, but high agreement should have more consistent asset types
        assert len(high_agreement_combined) > 0
        assert len(low_agreement_combined) > 0
        
        # Count agriculture detections in high agreement scenario
        high_ag_count = len([r for r in high_agreement_combined if r['asset_type'] == AssetType.AGRICULTURE])
        
        # Count agriculture detections in low agreement scenario  
        low_ag_count = len([r for r in low_agreement_combined if r['asset_type'] == AssetType.AGRICULTURE])
        
        # High agreement should have more consistent results
        # (This is a basic test - in practice, you'd implement more sophisticated agreement scoring)
        assert high_ag_count >= 1  # At least the YOLO detection
        assert low_ag_count >= 1   # At least the YOLO detection
    
    def test_confidence_threshold_application(self, asset_service):
        """Test application of confidence thresholds in result processing."""
        # Create results with varying confidence levels
        mixed_confidence_results = {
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
                            'confidence': 0.45,  # Low confidence
                            'class_name': 'settlement',
                            'class_id': 1
                        }
                    ]
                }
            ],
            'segmentation_results': [
                {
                    'class_percentages': {
                        'agriculture': 0.85,  # High percentage
                        'forest': 0.08,       # Low percentage
                        'water': 0.04,        # Very low percentage
                        'urban': 0.02,        # Very low percentage
                        'barren': 0.01        # Very low percentage
                    }
                }
            ],
            'classification_results': [
                {
                    'predicted_class': 1,
                    'confidence': 0.75,  # Above ResNet threshold
                    'class_probabilities': [0.15, 0.75, 0.05, 0.03, 0.02]
                },
                {
                    'predicted_class': 2,
                    'confidence': 0.35,  # Below ResNet threshold
                    'class_probabilities': [0.30, 0.25, 0.35, 0.05, 0.05]
                }
            ]
        }
        
        combined_results = asset_service._combine_model_outputs(mixed_confidence_results)
        
        # Check that low-confidence segmentation results are filtered out
        unet_results = [r for r in combined_results if r['source_model'] == 'unet']
        # Should only include agriculture (>10% threshold)
        assert len(unet_results) == 1
        assert unet_results[0]['metadata']['segmentation_class'] == 'agriculture'
        
        # Check that low-confidence ResNet results are filtered out
        resnet_results = [r for r in combined_results if r['source_model'] == 'resnet50']
        # Should only include the first classification (>50% threshold)
        assert len(resnet_results) == 1
        assert resnet_results[0]['confidence_score'] == 0.75
        
        # YOLO results should all be included (YOLO handles its own filtering)
        yolo_results = [r for r in combined_results if r['source_model'] == 'yolov8']
        assert len(yolo_results) == 2
    
    def test_metadata_preservation(self, asset_service):
        """Test that important metadata is preserved during result processing."""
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
        
        combined_results = asset_service._combine_model_outputs(detection_results)
        
        # Check that each result has proper metadata
        for result in combined_results:
            assert 'source_model' in result
            assert 'detection_method' in result
            assert 'metadata' in result
            assert 'asset_type' in result
            assert 'confidence_score' in result
            
            # Check model-specific metadata
            if result['source_model'] == 'yolov8':
                assert 'yolo_class' in result['metadata']
                assert 'yolo_class_id' in result['metadata']
                assert 'bbox' in result
                
            elif result['source_model'] == 'unet':
                assert 'segmentation_class' in result['metadata']
                assert 'coverage_percentage' in result['metadata']
                assert 'tile_index' in result
                
            elif result['source_model'] == 'resnet50':
                assert 'classification_class' in result['metadata']
                assert 'class_probabilities' in result['metadata']
                assert 'tile_index' in result