"""
Model Configuration Management for Asset Mapping Service.

This module provides configuration management for YOLOv8, U-Net, and ResNet-50 models
used in the asset mapping pipeline.
"""

import logging
from typing import Dict, Any, List
from pathlib import Path
from dataclasses import dataclass, field
import json
import os

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class YOLOConfig:
    """Configuration for YOLOv8 model."""
    model_path: str = 'yolov8_fra.pt'
    confidence_threshold: float = 0.7
    iou_threshold: float = 0.5
    classes: List[str] = field(default_factory=lambda: [
        'agriculture', 'settlement', 'water_body', 'road', 'forest', 'building'
    ])
    input_size: int = 640
    max_detections: int = 1000


@dataclass
class UNetConfig:
    """Configuration for U-Net segmentation model."""
    model_path: str = 'unet_segmentation.pt'
    input_size: tuple = (256, 256)
    classes: List[str] = field(default_factory=lambda: [
        'forest', 'agriculture', 'water', 'urban', 'barren'
    ])
    batch_size: int = 1
    confidence_threshold: float = 0.5


@dataclass
class ResNetConfig:
    """Configuration for ResNet-50 classification model."""
    model_path: str = 'resnet50_landuse.pt'
    input_size: tuple = (224, 224)
    classes: int = 8  # Number of land use classes
    batch_size: int = 1
    confidence_threshold: float = 0.6


class ModelConfig:
    """
    Central configuration management for all computer vision models.
    
    This class manages configuration for YOLOv8, U-Net, and ResNet-50 models,
    including loading from files, validation, and providing default values.
    """
    
    def __init__(self, config_file: str = None):
        """
        Initialize model configuration.
        
        Args:
            config_file: Optional path to configuration file
        """
        self.config_file = config_file or self._get_default_config_path()
        
        # Initialize default configurations
        self.yolo_config = YOLOConfig()
        self.unet_config = UNetConfig()
        self.resnet_config = ResNetConfig()
        
        # General processing configuration
        self.tile_size = 512
        self.tile_overlap = 64
        self.max_concurrent_tiles = 4
        self.enable_gpu = True
        self.gpu_memory_limit = 0.8  # Use 80% of GPU memory
        
        # Load configuration from file if it exists
        self._load_config()
        
        # Validate configuration
        self._validate_config()
        
        logger.info("ModelConfig initialized successfully")
    
    def _get_default_config_path(self) -> str:
        """Get default configuration file path."""
        return os.path.join(settings.AI_MODELS_PATH, 'model_config.json')
    
    def _load_config(self):
        """Load configuration from file."""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    config_data = json.load(f)
                
                self._update_config_from_dict(config_data)
                logger.info(f"Configuration loaded from {self.config_file}")
            else:
                logger.info(f"Configuration file not found at {self.config_file}, using defaults")
                # Create default configuration file
                self._save_default_config()
                
        except Exception as e:
            logger.warning(f"Failed to load configuration: {e}, using defaults")
    
    def _update_config_from_dict(self, config_data: Dict[str, Any]):
        """Update configuration from dictionary."""
        # Update YOLO configuration
        if 'yolo' in config_data:
            yolo_data = config_data['yolo']
            self.yolo_config.model_path = yolo_data.get('model_path', self.yolo_config.model_path)
            self.yolo_config.confidence_threshold = yolo_data.get('confidence_threshold', self.yolo_config.confidence_threshold)
            self.yolo_config.iou_threshold = yolo_data.get('iou_threshold', self.yolo_config.iou_threshold)
            self.yolo_config.classes = yolo_data.get('classes', self.yolo_config.classes)
            self.yolo_config.input_size = yolo_data.get('input_size', self.yolo_config.input_size)
            self.yolo_config.max_detections = yolo_data.get('max_detections', self.yolo_config.max_detections)
        
        # Update U-Net configuration
        if 'unet' in config_data:
            unet_data = config_data['unet']
            self.unet_config.model_path = unet_data.get('model_path', self.unet_config.model_path)
            self.unet_config.input_size = tuple(unet_data.get('input_size', self.unet_config.input_size))
            self.unet_config.classes = unet_data.get('classes', self.unet_config.classes)
            self.unet_config.batch_size = unet_data.get('batch_size', self.unet_config.batch_size)
            self.unet_config.confidence_threshold = unet_data.get('confidence_threshold', self.unet_config.confidence_threshold)
        
        # Update ResNet configuration
        if 'resnet' in config_data:
            resnet_data = config_data['resnet']
            self.resnet_config.model_path = resnet_data.get('model_path', self.resnet_config.model_path)
            self.resnet_config.input_size = tuple(resnet_data.get('input_size', self.resnet_config.input_size))
            self.resnet_config.classes = resnet_data.get('classes', self.resnet_config.classes)
            self.resnet_config.batch_size = resnet_data.get('batch_size', self.resnet_config.batch_size)
            self.resnet_config.confidence_threshold = resnet_data.get('confidence_threshold', self.resnet_config.confidence_threshold)
        
        # Update general configuration
        if 'processing' in config_data:
            processing_data = config_data['processing']
            self.tile_size = processing_data.get('tile_size', self.tile_size)
            self.tile_overlap = processing_data.get('tile_overlap', self.tile_overlap)
            self.max_concurrent_tiles = processing_data.get('max_concurrent_tiles', self.max_concurrent_tiles)
            self.enable_gpu = processing_data.get('enable_gpu', self.enable_gpu)
            self.gpu_memory_limit = processing_data.get('gpu_memory_limit', self.gpu_memory_limit)
    
    def _validate_config(self):
        """Validate configuration values."""
        # Validate YOLO configuration
        if not 0.0 <= self.yolo_config.confidence_threshold <= 1.0:
            logger.warning("Invalid YOLO confidence threshold, using default 0.7")
            self.yolo_config.confidence_threshold = 0.7
        
        if not 0.0 <= self.yolo_config.iou_threshold <= 1.0:
            logger.warning("Invalid YOLO IoU threshold, using default 0.5")
            self.yolo_config.iou_threshold = 0.5
        
        # Validate U-Net configuration
        if not 0.0 <= self.unet_config.confidence_threshold <= 1.0:
            logger.warning("Invalid U-Net confidence threshold, using default 0.5")
            self.unet_config.confidence_threshold = 0.5
        
        if len(self.unet_config.input_size) != 2:
            logger.warning("Invalid U-Net input size, using default (256, 256)")
            self.unet_config.input_size = (256, 256)
        
        # Validate ResNet configuration
        if not 0.0 <= self.resnet_config.confidence_threshold <= 1.0:
            logger.warning("Invalid ResNet confidence threshold, using default 0.6")
            self.resnet_config.confidence_threshold = 0.6
        
        if len(self.resnet_config.input_size) != 2:
            logger.warning("Invalid ResNet input size, using default (224, 224)")
            self.resnet_config.input_size = (224, 224)
        
        # Validate processing configuration
        if self.tile_size < 64 or self.tile_size > 2048:
            logger.warning("Invalid tile size, using default 512")
            self.tile_size = 512
        
        if self.tile_overlap < 0 or self.tile_overlap >= self.tile_size:
            logger.warning("Invalid tile overlap, using default 64")
            self.tile_overlap = 64
        
        if self.max_concurrent_tiles < 1:
            logger.warning("Invalid max concurrent tiles, using default 4")
            self.max_concurrent_tiles = 4
        
        if not 0.1 <= self.gpu_memory_limit <= 1.0:
            logger.warning("Invalid GPU memory limit, using default 0.8")
            self.gpu_memory_limit = 0.8
    
    def _save_default_config(self):
        """Save default configuration to file."""
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
            
            config_data = self.to_dict()
            
            with open(self.config_file, 'w') as f:
                json.dump(config_data, f, indent=2)
            
            logger.info(f"Default configuration saved to {self.config_file}")
            
        except Exception as e:
            logger.warning(f"Failed to save default configuration: {e}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            'yolo': {
                'model_path': self.yolo_config.model_path,
                'confidence_threshold': self.yolo_config.confidence_threshold,
                'iou_threshold': self.yolo_config.iou_threshold,
                'classes': self.yolo_config.classes,
                'input_size': self.yolo_config.input_size,
                'max_detections': self.yolo_config.max_detections
            },
            'unet': {
                'model_path': self.unet_config.model_path,
                'input_size': list(self.unet_config.input_size),
                'classes': self.unet_config.classes,
                'batch_size': self.unet_config.batch_size,
                'confidence_threshold': self.unet_config.confidence_threshold
            },
            'resnet': {
                'model_path': self.resnet_config.model_path,
                'input_size': list(self.resnet_config.input_size),
                'classes': self.resnet_config.classes,
                'batch_size': self.resnet_config.batch_size,
                'confidence_threshold': self.resnet_config.confidence_threshold
            },
            'processing': {
                'tile_size': self.tile_size,
                'tile_overlap': self.tile_overlap,
                'max_concurrent_tiles': self.max_concurrent_tiles,
                'enable_gpu': self.enable_gpu,
                'gpu_memory_limit': self.gpu_memory_limit
            }
        }
    
    def get_model_paths(self) -> Dict[str, str]:
        """Get all model file paths."""
        base_path = Path(settings.AI_MODELS_PATH)
        
        return {
            'yolo': str(base_path / self.yolo_config.model_path),
            'unet': str(base_path / self.unet_config.model_path),
            'resnet': str(base_path / self.resnet_config.model_path)
        }
    
    def validate_model_files(self) -> Dict[str, bool]:
        """Validate that model files exist."""
        model_paths = self.get_model_paths()
        validation_results = {}
        
        for model_name, model_path in model_paths.items():
            exists = os.path.exists(model_path)
            validation_results[model_name] = exists
            
            if not exists:
                logger.warning(f"{model_name} model file not found at {model_path}")
            else:
                logger.info(f"{model_name} model file found at {model_path}")
        
        return validation_results
    
    def get_yolo_class_mapping(self) -> Dict[int, str]:
        """Get YOLO class ID to name mapping."""
        return {i: class_name for i, class_name in enumerate(self.yolo_config.classes)}
    
    def get_unet_class_mapping(self) -> Dict[int, str]:
        """Get U-Net class ID to name mapping."""
        return {i: class_name for i, class_name in enumerate(self.unet_config.classes)}
    
    def update_confidence_thresholds(
        self, 
        yolo_threshold: float = None,
        unet_threshold: float = None,
        resnet_threshold: float = None
    ):
        """
        Update confidence thresholds for models.
        
        Args:
            yolo_threshold: New YOLO confidence threshold
            unet_threshold: New U-Net confidence threshold
            resnet_threshold: New ResNet confidence threshold
        """
        if yolo_threshold is not None:
            if 0.0 <= yolo_threshold <= 1.0:
                self.yolo_config.confidence_threshold = yolo_threshold
                logger.info(f"Updated YOLO confidence threshold to {yolo_threshold}")
            else:
                logger.warning(f"Invalid YOLO threshold {yolo_threshold}, keeping current value")
        
        if unet_threshold is not None:
            if 0.0 <= unet_threshold <= 1.0:
                self.unet_config.confidence_threshold = unet_threshold
                logger.info(f"Updated U-Net confidence threshold to {unet_threshold}")
            else:
                logger.warning(f"Invalid U-Net threshold {unet_threshold}, keeping current value")
        
        if resnet_threshold is not None:
            if 0.0 <= resnet_threshold <= 1.0:
                self.resnet_config.confidence_threshold = resnet_threshold
                logger.info(f"Updated ResNet confidence threshold to {resnet_threshold}")
            else:
                logger.warning(f"Invalid ResNet threshold {resnet_threshold}, keeping current value")
    
    def get_processing_config(self) -> Dict[str, Any]:
        """Get processing configuration."""
        return {
            'tile_size': self.tile_size,
            'tile_overlap': self.tile_overlap,
            'max_concurrent_tiles': self.max_concurrent_tiles,
            'enable_gpu': self.enable_gpu,
            'gpu_memory_limit': self.gpu_memory_limit
        }
    
    def optimize_for_hardware(self):
        """Optimize configuration based on available hardware."""
        try:
            import torch
            import tensorflow as tf
            
            # Check GPU availability
            gpu_available = torch.cuda.is_available() and len(tf.config.list_physical_devices('GPU')) > 0
            
            if gpu_available:
                # Get GPU memory
                if torch.cuda.is_available():
                    gpu_memory = torch.cuda.get_device_properties(0).total_memory / (1024**3)  # GB
                    
                    # Adjust batch sizes and concurrent tiles based on GPU memory
                    if gpu_memory >= 8:  # 8GB+ GPU
                        self.max_concurrent_tiles = 8
                        self.unet_config.batch_size = 2
                        self.resnet_config.batch_size = 4
                    elif gpu_memory >= 4:  # 4GB+ GPU
                        self.max_concurrent_tiles = 4
                        self.unet_config.batch_size = 1
                        self.resnet_config.batch_size = 2
                    else:  # Less than 4GB GPU
                        self.max_concurrent_tiles = 2
                        self.unet_config.batch_size = 1
                        self.resnet_config.batch_size = 1
                    
                    logger.info(f"Optimized for GPU with {gpu_memory:.1f}GB memory")
                
                self.enable_gpu = True
            else:
                # CPU-only optimization
                self.enable_gpu = False
                self.max_concurrent_tiles = 2
                self.unet_config.batch_size = 1
                self.resnet_config.batch_size = 1
                
                logger.info("Optimized for CPU-only processing")
                
        except Exception as e:
            logger.warning(f"Hardware optimization failed: {e}")
    
    def __str__(self) -> str:
        """String representation of configuration."""
        return f"ModelConfig(tile_size={self.tile_size}, gpu_enabled={self.enable_gpu})"
    
    def __repr__(self) -> str:
        """Detailed string representation."""
        return (f"ModelConfig(yolo_threshold={self.yolo_config.confidence_threshold}, "
                f"unet_threshold={self.unet_config.confidence_threshold}, "
                f"resnet_threshold={self.resnet_config.confidence_threshold}, "
                f"tile_size={self.tile_size})")


# Global configuration instance
_model_config_instance = None


def get_model_config() -> ModelConfig:
    """Get global model configuration instance."""
    global _model_config_instance
    
    if _model_config_instance is None:
        _model_config_instance = ModelConfig()
        _model_config_instance.optimize_for_hardware()
    
    return _model_config_instance


def reload_model_config(config_file: str = None) -> ModelConfig:
    """Reload model configuration from file."""
    global _model_config_instance
    
    _model_config_instance = ModelConfig(config_file)
    _model_config_instance.optimize_for_hardware()
    
    return _model_config_instance