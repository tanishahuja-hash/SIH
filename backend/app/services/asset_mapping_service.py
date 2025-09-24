"""
Asset Mapping Service for computer vision-based satellite imagery analysis.

This service provides the foundation for detecting and analyzing assets in satellite imagery
using YOLOv8, U-Net, and ResNet-50 models for comprehensive land use analysis.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
import torch
import torchvision.transforms as transforms
from ultralytics import YOLO
import tensorflow as tf
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.detected_asset import DetectedAsset, AssetType
from app.services.satellite_image_preprocessor import SatelliteImagePreprocessor
from app.utils.model_config import ModelConfig

logger = logging.getLogger(__name__)


class AssetMappingService:
    """
    Main service for asset mapping using computer vision models.
    
    This service orchestrates the entire asset detection pipeline:
    1. Image preprocessing and tile generation
    2. Model inference using YOLOv8, U-Net, and ResNet-50
    3. Result combination and confidence scoring
    4. Asset storage and retrieval
    """
    
    def __init__(self, db_session: Session):
        """
        Initialize the Asset Mapping Service.
        
        Args:
            db_session: Database session for storing results
        """
        self.db_session = db_session
        self.preprocessor = SatelliteImagePreprocessor()
        self.model_config = ModelConfig()
        
        # Model instances (loaded lazily)
        self._yolo_model = None
        self._unet_model = None
        self._resnet_model = None
        
        # Processing statistics
        self.processing_stats = {
            'images_processed': 0,
            'assets_detected': 0,
            'processing_time_total': 0.0,
            'last_processing_time': 0.0
        }
        
        logger.info("AssetMappingService initialized")
    
    @property
    def yolo_model(self) -> YOLO:
        """Lazy loading of YOLOv8 model."""
        if self._yolo_model is None:
            self._yolo_model = self._load_yolo_model()
        return self._yolo_model
    
    @property
    def unet_model(self) -> tf.keras.Model:
        """Lazy loading of U-Net model."""
        if self._unet_model is None:
            self._unet_model = self._load_unet_model()
        return self._unet_model
    
    @property
    def resnet_model(self) -> tf.keras.Model:
        """Lazy loading of ResNet-50 model."""
        if self._resnet_model is None:
            self._resnet_model = self._load_resnet_model()
        return self._resnet_model
    
    def _load_yolo_model(self) -> YOLO:
        """
        Load YOLOv8 model for object detection.
        
        Returns:
            Loaded YOLOv8 model
        """
        try:
            model_path = Path(settings.AI_MODELS_PATH) / self.model_config.yolo_config.model_path
            if not model_path.exists():
                logger.warning(f"YOLOv8 model not found at {model_path}, using default model")
                model = YOLO('yolov8n.pt')  # Use nano model as fallback
            else:
                model = YOLO(str(model_path))
            
            logger.info(f"YOLOv8 model loaded successfully from {model_path}")
            return model
            
        except Exception as e:
            logger.error(f"Failed to load YOLOv8 model: {e}")
            raise RuntimeError(f"YOLOv8 model loading failed: {e}")
    
    def _load_unet_model(self) -> tf.keras.Model:
        """
        Load U-Net model for land use segmentation.
        
        Returns:
            Loaded U-Net model
        """
        try:
            model_path = Path(settings.AI_MODELS_PATH) / self.model_config.unet_config.model_path
            if not model_path.exists():
                logger.warning(f"U-Net model not found at {model_path}, creating placeholder model")
                # Create a simple placeholder model for development
                model = self._create_placeholder_unet_model()
            else:
                model = tf.keras.models.load_model(str(model_path))
            
            logger.info(f"U-Net model loaded successfully")
            return model
            
        except Exception as e:
            logger.error(f"Failed to load U-Net model: {e}")
            raise RuntimeError(f"U-Net model loading failed: {e}")
    
    def _load_resnet_model(self) -> tf.keras.Model:
        """
        Load ResNet-50 model for terrain classification.
        
        Returns:
            Loaded ResNet-50 model
        """
        try:
            model_path = Path(settings.AI_MODELS_PATH) / self.model_config.resnet_config.model_path
            if not model_path.exists():
                logger.warning(f"ResNet-50 model not found at {model_path}, creating placeholder model")
                # Create a simple placeholder model for development
                model = self._create_placeholder_resnet_model()
            else:
                model = tf.keras.models.load_model(str(model_path))
            
            logger.info(f"ResNet-50 model loaded successfully")
            return model
            
        except Exception as e:
            logger.error(f"Failed to load ResNet-50 model: {e}")
            raise RuntimeError(f"ResNet-50 model loading failed: {e}")
    
    def _create_placeholder_unet_model(self) -> tf.keras.Model:
        """Create a placeholder U-Net model for development."""
        input_size = self.model_config.unet_config.input_size
        num_classes = len(self.model_config.unet_config.classes)
        
        inputs = tf.keras.layers.Input(shape=(*input_size, 3))
        x = tf.keras.layers.Conv2D(64, 3, activation='relu', padding='same')(inputs)
        x = tf.keras.layers.Conv2D(64, 3, activation='relu', padding='same')(x)
        x = tf.keras.layers.Conv2D(num_classes, 1, activation='softmax')(x)
        
        model = tf.keras.Model(inputs, x)
        model.compile(optimizer='adam', loss='categorical_crossentropy')
        
        logger.info("Created placeholder U-Net model for development")
        return model
    
    def _create_placeholder_resnet_model(self) -> tf.keras.Model:
        """Create a placeholder ResNet-50 model for development."""
        input_size = self.model_config.resnet_config.input_size
        num_classes = self.model_config.resnet_config.classes
        
        inputs = tf.keras.layers.Input(shape=(*input_size, 3))
        x = tf.keras.layers.Conv2D(64, 7, strides=2, activation='relu', padding='same')(inputs)
        x = tf.keras.layers.GlobalAveragePooling2D()(x)
        x = tf.keras.layers.Dense(128, activation='relu')(x)
        outputs = tf.keras.layers.Dense(num_classes, activation='softmax')(x)
        
        model = tf.keras.Model(inputs, outputs)
        model.compile(optimizer='adam', loss='categorical_crossentropy')
        
        logger.info("Created placeholder ResNet-50 model for development")
        return model
    
    async def process_satellite_image(
        self, 
        image_data: bytes, 
        coordinates: Tuple[float, float, float, float],
        village_id: Optional[str] = None,
        satellite_source: str = "unknown"
    ) -> Dict[str, Any]:
        """
        Process satellite imagery for asset detection.
        
        Args:
            image_data: Raw satellite image data
            coordinates: Bounding box coordinates (min_lon, min_lat, max_lon, max_lat)
            village_id: Optional village ID for associating detected assets
            satellite_source: Source of satellite imagery
            
        Returns:
            Dictionary containing detected assets and processing metadata
        """
        start_time = datetime.now()
        
        try:
            logger.info(f"Starting satellite image processing for coordinates: {coordinates}")
            
            # Step 1: Preprocess satellite imagery
            processed_tiles = await self.preprocessor.create_tiles(
                image_data, 
                tile_size=self.model_config.tile_size
            )
            
            logger.info(f"Created {len(processed_tiles)} tiles for processing")
            
            # Step 2: Run computer vision models
            detection_results = await self._run_detection_pipeline(processed_tiles)
            
            # Step 3: Combine results and calculate confidence scores
            combined_results = self._combine_model_outputs(detection_results)
            
            # Step 4: Create processing metadata
            processing_time = (datetime.now() - start_time).total_seconds()
            metadata = self._create_processing_metadata(
                processing_time, 
                len(processed_tiles),
                satellite_source,
                coordinates
            )
            
            # Update statistics
            self._update_processing_stats(processing_time, len(combined_results))
            
            result = {
                'assets': combined_results,
                'processing_metadata': metadata,
                'confidence_summary': self._calculate_confidence_summary(combined_results)
            }
            
            logger.info(f"Satellite image processing completed in {processing_time:.2f} seconds")
            return result
            
        except Exception as e:
            logger.error(f"Error processing satellite image: {e}")
            raise RuntimeError(f"Satellite image processing failed: {e}")
    
    async def _run_detection_pipeline(self, processed_tiles: List[np.ndarray]) -> Dict[str, Any]:
        """
        Run the complete detection pipeline on processed tiles.
        
        Args:
            processed_tiles: List of preprocessed image tiles
            
        Returns:
            Combined detection results from all models
        """
        detection_results = {
            'object_detections': [],
            'segmentation_results': [],
            'classification_results': []
        }
        
        # Process each tile through all models
        for i, tile in enumerate(processed_tiles):
            logger.debug(f"Processing tile {i+1}/{len(processed_tiles)}")
            
            # YOLOv8 object detection
            yolo_results = await self._run_yolo_detection(tile)
            detection_results['object_detections'].append(yolo_results)
            
            # U-Net segmentation
            unet_results = await self._run_unet_segmentation(tile)
            detection_results['segmentation_results'].append(unet_results)
            
            # ResNet-50 classification
            resnet_results = await self._run_resnet_classification(tile)
            detection_results['classification_results'].append(resnet_results)
        
        return detection_results
    
    async def _run_yolo_detection(self, tile: np.ndarray) -> Dict[str, Any]:
        """Run YOLOv8 object detection on a tile."""
        try:
            # Convert numpy array to PIL Image for YOLO
            if tile.dtype != np.uint8:
                tile = (tile * 255).astype(np.uint8)
            
            pil_image = Image.fromarray(tile)
            
            # Run YOLO detection
            results = self.yolo_model(pil_image, conf=self.model_config.yolo_config.confidence_threshold)
            
            detections = []
            for result in results:
                if result.boxes is not None:
                    for box in result.boxes:
                        detection = {
                            'bbox': box.xyxy[0].cpu().numpy().tolist(),
                            'confidence': float(box.conf[0].cpu().numpy()),
                            'class_id': int(box.cls[0].cpu().numpy()),
                            'class_name': self.yolo_model.names[int(box.cls[0].cpu().numpy())]
                        }
                        detections.append(detection)
            
            return {'detections': detections}
            
        except Exception as e:
            logger.error(f"YOLO detection failed: {e}")
            return {'detections': []}
    
    async def _run_unet_segmentation(self, tile: np.ndarray) -> Dict[str, Any]:
        """Run U-Net segmentation on a tile."""
        try:
            # Resize tile to model input size
            input_size = self.model_config.unet_config.input_size
            resized_tile = cv2.resize(tile, input_size)
            
            # Normalize and add batch dimension
            if resized_tile.dtype != np.float32:
                resized_tile = resized_tile.astype(np.float32) / 255.0
            
            input_tensor = np.expand_dims(resized_tile, axis=0)
            
            # Run segmentation
            prediction = self.unet_model.predict(input_tensor, verbose=0)
            
            # Process segmentation results
            segmentation_map = np.argmax(prediction[0], axis=-1)
            
            # Calculate class percentages
            class_percentages = {}
            for class_id, class_name in enumerate(self.model_config.unet_config.classes):
                percentage = np.sum(segmentation_map == class_id) / segmentation_map.size
                class_percentages[class_name] = float(percentage)
            
            return {
                'segmentation_map': segmentation_map.tolist(),
                'class_percentages': class_percentages
            }
            
        except Exception as e:
            logger.error(f"U-Net segmentation failed: {e}")
            return {'segmentation_map': [], 'class_percentages': {}}
    
    async def _run_resnet_classification(self, tile: np.ndarray) -> Dict[str, Any]:
        """Run ResNet-50 classification on a tile."""
        try:
            # Resize tile to model input size
            input_size = self.model_config.resnet_config.input_size
            resized_tile = cv2.resize(tile, input_size)
            
            # Normalize and add batch dimension
            if resized_tile.dtype != np.float32:
                resized_tile = resized_tile.astype(np.float32) / 255.0
            
            input_tensor = np.expand_dims(resized_tile, axis=0)
            
            # Run classification
            prediction = self.resnet_model.predict(input_tensor, verbose=0)
            
            # Get top predictions
            top_class = np.argmax(prediction[0])
            confidence = float(prediction[0][top_class])
            
            return {
                'predicted_class': int(top_class),
                'confidence': confidence,
                'class_probabilities': prediction[0].tolist()
            }
            
        except Exception as e:
            logger.error(f"ResNet classification failed: {e}")
            return {'predicted_class': 0, 'confidence': 0.0, 'class_probabilities': []}
    
    def _combine_model_outputs(self, detection_results: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Combine outputs from multiple CV models into unified asset detections.
        
        Args:
            detection_results: Results from all CV models
            
        Returns:
            List of combined asset detections
        """
        combined_assets = []
        
        # Process object detections from YOLO
        for tile_detections in detection_results['object_detections']:
            for detection in tile_detections['detections']:
                asset = {
                    'asset_type': self._map_yolo_class_to_asset_type(detection['class_name']),
                    'detection_method': 'object_detection',
                    'confidence_score': detection['confidence'],
                    'bbox': detection['bbox'],
                    'source_model': 'yolov8',
                    'metadata': {
                        'yolo_class': detection['class_name'],
                        'yolo_class_id': detection['class_id']
                    }
                }
                combined_assets.append(asset)
        
        # Process segmentation results from U-Net
        for i, tile_segmentation in enumerate(detection_results['segmentation_results']):
            for class_name, percentage in tile_segmentation['class_percentages'].items():
                if percentage > 0.1:  # Only include significant segments
                    asset = {
                        'asset_type': self._map_unet_class_to_asset_type(class_name),
                        'detection_method': 'segmentation',
                        'confidence_score': percentage,
                        'tile_index': i,
                        'source_model': 'unet',
                        'metadata': {
                            'segmentation_class': class_name,
                            'coverage_percentage': percentage
                        }
                    }
                    combined_assets.append(asset)
        
        # Process classification results from ResNet
        for i, tile_classification in enumerate(detection_results['classification_results']):
            if tile_classification['confidence'] > 0.5:  # Only include confident classifications
                asset = {
                    'asset_type': self._map_resnet_class_to_asset_type(tile_classification['predicted_class']),
                    'detection_method': 'classification',
                    'confidence_score': tile_classification['confidence'],
                    'tile_index': i,
                    'source_model': 'resnet50',
                    'metadata': {
                        'classification_class': tile_classification['predicted_class'],
                        'class_probabilities': tile_classification['class_probabilities']
                    }
                }
                combined_assets.append(asset)
        
        return combined_assets
    
    def _map_yolo_class_to_asset_type(self, yolo_class: str) -> str:
        """Map YOLO class names to asset types."""
        mapping = {
            'agriculture': AssetType.AGRICULTURE,
            'settlement': AssetType.SETTLEMENT,
            'water_body': AssetType.WATER_BODY,
            'road': AssetType.INFRASTRUCTURE,
            'building': AssetType.SETTLEMENT,
            'crop': AssetType.AGRICULTURE,
            'forest': AssetType.FOREST
        }
        return mapping.get(yolo_class.lower(), AssetType.INFRASTRUCTURE)
    
    def _map_unet_class_to_asset_type(self, unet_class: str) -> str:
        """Map U-Net class names to asset types."""
        mapping = {
            'forest': AssetType.FOREST,
            'agriculture': AssetType.AGRICULTURE,
            'water': AssetType.WATER_BODY,
            'urban': AssetType.SETTLEMENT,
            'barren': AssetType.INFRASTRUCTURE
        }
        return mapping.get(unet_class.lower(), AssetType.INFRASTRUCTURE)
    
    def _map_resnet_class_to_asset_type(self, class_id: int) -> str:
        """Map ResNet class IDs to asset types."""
        # This mapping would be based on the specific ResNet model training
        # For now, using a simple mapping
        if class_id < 2:
            return AssetType.FOREST
        elif class_id < 4:
            return AssetType.AGRICULTURE
        elif class_id < 6:
            return AssetType.WATER_BODY
        else:
            return AssetType.SETTLEMENT
    
    def _create_processing_metadata(
        self, 
        processing_time: float, 
        num_tiles: int,
        satellite_source: str,
        coordinates: Tuple[float, float, float, float]
    ) -> Dict[str, Any]:
        """Create processing metadata."""
        return {
            'processing_time_seconds': processing_time,
            'num_tiles_processed': num_tiles,
            'satellite_source': satellite_source,
            'coordinates': coordinates,
            'model_versions': {
                'yolo': 'yolov8n',  # This would be dynamic based on loaded model
                'unet': 'custom_unet_v1',
                'resnet': 'resnet50_v1'
            },
            'processing_timestamp': datetime.now().isoformat(),
            'tile_size': self.model_config.tile_size
        }
    
    def _calculate_confidence_summary(self, assets: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate confidence summary statistics."""
        if not assets:
            return {'mean_confidence': 0.0, 'min_confidence': 0.0, 'max_confidence': 0.0, 'total_detections': 0}
        
        confidences = [asset['confidence_score'] for asset in assets]
        
        return {
            'mean_confidence': np.mean(confidences),
            'min_confidence': np.min(confidences),
            'max_confidence': np.max(confidences),
            'std_confidence': np.std(confidences),
            'total_detections': len(assets)
        }
    
    def _update_processing_stats(self, processing_time: float, num_assets: int):
        """Update processing statistics."""
        self.processing_stats['images_processed'] += 1
        self.processing_stats['assets_detected'] += num_assets
        self.processing_stats['processing_time_total'] += processing_time
        self.processing_stats['last_processing_time'] = processing_time
    
    def get_processing_stats(self) -> Dict[str, Any]:
        """Get current processing statistics."""
        stats = self.processing_stats.copy()
        if stats['images_processed'] > 0:
            stats['average_processing_time'] = stats['processing_time_total'] / stats['images_processed']
            stats['average_assets_per_image'] = stats['assets_detected'] / stats['images_processed']
        else:
            stats['average_processing_time'] = 0.0
            stats['average_assets_per_image'] = 0.0
        
        return stats