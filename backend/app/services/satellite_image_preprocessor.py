"""
Satellite Image Preprocessor for asset mapping pipeline.

This module handles preprocessing of satellite imagery including:
- Image tile generation and optimization
- Normalization and enhancement
- Format conversion and validation
"""

import asyncio
import logging
from typing import List, Tuple, Optional, Dict, Any
import numpy as np
import cv2
from PIL import Image, ImageEnhance
import io
from pathlib import Path
import rasterio
from rasterio.windows import Window
from rasterio.transform import from_bounds
import geopandas as gpd
from shapely.geometry import box

logger = logging.getLogger(__name__)


class SatelliteImagePreprocessor:
    """
    Preprocessor for satellite imagery to prepare data for computer vision models.
    
    This class handles:
    - Image loading and validation
    - Tile generation with overlap
    - Image enhancement and normalization
    - Format conversion for different models
    """
    
    def __init__(self):
        """Initialize the satellite image preprocessor."""
        self.supported_formats = ['.tif', '.tiff', '.jpg', '.jpeg', '.png']
        self.default_tile_size = 512
        self.default_overlap = 64  # pixels
        self.max_image_size = 10000  # Maximum dimension in pixels
        
        logger.info("SatelliteImagePreprocessor initialized")
    
    async def create_tiles(
        self, 
        image_data: bytes, 
        tile_size: int = 512,
        overlap: int = 64,
        normalize: bool = True
    ) -> List[np.ndarray]:
        """
        Create tiles from satellite image data.
        
        Args:
            image_data: Raw image data as bytes
            tile_size: Size of each tile (square)
            overlap: Overlap between tiles in pixels
            normalize: Whether to normalize pixel values
            
        Returns:
            List of image tiles as numpy arrays
        """
        try:
            logger.info(f"Creating tiles with size {tile_size}x{tile_size} and overlap {overlap}")
            
            # Load and validate image
            image = await self._load_image_from_bytes(image_data)
            
            # Validate image dimensions
            if not self._validate_image_dimensions(image):
                raise ValueError("Image dimensions exceed maximum allowed size")
            
            # Convert to numpy array
            image_array = np.array(image)
            
            # Ensure 3 channels (RGB)
            if len(image_array.shape) == 2:
                image_array = cv2.cvtColor(image_array, cv2.COLOR_GRAY2RGB)
            elif image_array.shape[2] == 4:  # RGBA
                image_array = cv2.cvtColor(image_array, cv2.COLOR_RGBA2RGB)
            
            # Generate tiles
            tiles = self._generate_tiles(image_array, tile_size, overlap)
            
            # Normalize if requested
            if normalize:
                tiles = [self._normalize_tile(tile) for tile in tiles]
            
            # Enhance tiles
            enhanced_tiles = []
            for tile in tiles:
                enhanced_tile = await self._enhance_tile(tile)
                enhanced_tiles.append(enhanced_tile)
            
            logger.info(f"Successfully created {len(enhanced_tiles)} tiles")
            return enhanced_tiles
            
        except Exception as e:
            logger.error(f"Error creating tiles: {e}")
            raise RuntimeError(f"Tile creation failed: {e}")
    
    async def _load_image_from_bytes(self, image_data: bytes) -> Image.Image:
        """
        Load image from bytes data.
        
        Args:
            image_data: Raw image data
            
        Returns:
            PIL Image object
        """
        try:
            # Try to load as regular image first
            image_buffer = io.BytesIO(image_data)
            image = Image.open(image_buffer)
            
            # Convert to RGB if necessary
            if image.mode != 'RGB':
                image = image.convert('RGB')
            
            return image
            
        except Exception as e:
            # Try to load as GeoTIFF using rasterio
            try:
                return await self._load_geotiff_from_bytes(image_data)
            except Exception as geo_e:
                logger.error(f"Failed to load image as regular format: {e}")
                logger.error(f"Failed to load image as GeoTIFF: {geo_e}")
                raise ValueError(f"Unsupported image format or corrupted data")
    
    async def _load_geotiff_from_bytes(self, image_data: bytes) -> Image.Image:
        """
        Load GeoTIFF from bytes using rasterio.
        
        Args:
            image_data: Raw GeoTIFF data
            
        Returns:
            PIL Image object
        """
        try:
            # Create a temporary file-like object
            image_buffer = io.BytesIO(image_data)
            
            with rasterio.open(image_buffer) as src:
                # Read the image data
                if src.count >= 3:
                    # RGB or multispectral
                    red = src.read(1)
                    green = src.read(2)
                    blue = src.read(3)
                    
                    # Stack channels
                    rgb_array = np.stack([red, green, blue], axis=-1)
                    
                    # Normalize to 0-255 range
                    rgb_array = self._normalize_to_uint8(rgb_array)
                    
                    # Convert to PIL Image
                    image = Image.fromarray(rgb_array)
                    
                else:
                    # Single band - convert to grayscale then RGB
                    band = src.read(1)
                    band_normalized = self._normalize_to_uint8(band)
                    
                    # Convert grayscale to RGB
                    rgb_array = np.stack([band_normalized] * 3, axis=-1)
                    image = Image.fromarray(rgb_array)
                
                return image
                
        except Exception as e:
            logger.error(f"Failed to load GeoTIFF: {e}")
            raise ValueError(f"Invalid GeoTIFF format: {e}")
    
    def _normalize_to_uint8(self, array: np.ndarray) -> np.ndarray:
        """
        Normalize array to uint8 range (0-255).
        
        Args:
            array: Input array
            
        Returns:
            Normalized array as uint8
        """
        # Handle different data types
        if array.dtype == np.uint8:
            return array
        
        # Normalize to 0-1 range first
        array_min = np.min(array)
        array_max = np.max(array)
        
        if array_max > array_min:
            normalized = (array - array_min) / (array_max - array_min)
        else:
            normalized = np.zeros_like(array, dtype=np.float32)
        
        # Convert to 0-255 range
        return (normalized * 255).astype(np.uint8)
    
    def _validate_image_dimensions(self, image: Image.Image) -> bool:
        """
        Validate image dimensions.
        
        Args:
            image: PIL Image object
            
        Returns:
            True if dimensions are valid
        """
        width, height = image.size
        
        if width > self.max_image_size or height > self.max_image_size:
            logger.warning(f"Image dimensions ({width}x{height}) exceed maximum ({self.max_image_size})")
            return False
        
        if width < 64 or height < 64:
            logger.warning(f"Image dimensions ({width}x{height}) are too small (minimum 64x64)")
            return False
        
        return True
    
    def _generate_tiles(
        self, 
        image_array: np.ndarray, 
        tile_size: int, 
        overlap: int
    ) -> List[np.ndarray]:
        """
        Generate overlapping tiles from image array.
        
        Args:
            image_array: Input image as numpy array
            tile_size: Size of each tile
            overlap: Overlap between tiles
            
        Returns:
            List of tile arrays
        """
        height, width = image_array.shape[:2]
        tiles = []
        
        # Calculate step size (tile_size - overlap)
        step_size = tile_size - overlap
        
        # Generate tiles with overlap
        for y in range(0, height - tile_size + 1, step_size):
            for x in range(0, width - tile_size + 1, step_size):
                # Extract tile
                tile = image_array[y:y + tile_size, x:x + tile_size]
                
                # Ensure tile has correct dimensions
                if tile.shape[0] == tile_size and tile.shape[1] == tile_size:
                    tiles.append(tile)
        
        # Handle edge cases - tiles at the borders
        # Right edge
        if width % step_size != 0:
            for y in range(0, height - tile_size + 1, step_size):
                x = width - tile_size
                tile = image_array[y:y + tile_size, x:x + tile_size]
                if tile.shape[0] == tile_size and tile.shape[1] == tile_size:
                    tiles.append(tile)
        
        # Bottom edge
        if height % step_size != 0:
            for x in range(0, width - tile_size + 1, step_size):
                y = height - tile_size
                tile = image_array[y:y + tile_size, x:x + tile_size]
                if tile.shape[0] == tile_size and tile.shape[1] == tile_size:
                    tiles.append(tile)
        
        # Bottom-right corner
        if width % step_size != 0 and height % step_size != 0:
            y = height - tile_size
            x = width - tile_size
            tile = image_array[y:y + tile_size, x:x + tile_size]
            if tile.shape[0] == tile_size and tile.shape[1] == tile_size:
                tiles.append(tile)
        
        logger.debug(f"Generated {len(tiles)} tiles from {width}x{height} image")
        return tiles
    
    def _normalize_tile(self, tile: np.ndarray) -> np.ndarray:
        """
        Normalize tile pixel values to 0-1 range.
        
        Args:
            tile: Input tile array
            
        Returns:
            Normalized tile array
        """
        if tile.dtype == np.uint8:
            return tile.astype(np.float32) / 255.0
        elif tile.dtype == np.uint16:
            return tile.astype(np.float32) / 65535.0
        else:
            # Already float, normalize to 0-1 range
            tile_min = np.min(tile)
            tile_max = np.max(tile)
            
            if tile_max > tile_min:
                return (tile - tile_min) / (tile_max - tile_min)
            else:
                return np.zeros_like(tile, dtype=np.float32)
    
    async def _enhance_tile(self, tile: np.ndarray) -> np.ndarray:
        """
        Enhance tile quality for better model performance.
        
        Args:
            tile: Input tile array
            
        Returns:
            Enhanced tile array
        """
        try:
            # Convert to PIL Image for enhancement
            if tile.dtype == np.float32:
                # Convert to uint8 for PIL operations
                tile_uint8 = (tile * 255).astype(np.uint8)
            else:
                tile_uint8 = tile.astype(np.uint8)
            
            pil_image = Image.fromarray(tile_uint8)
            
            # Apply enhancements
            # 1. Contrast enhancement
            contrast_enhancer = ImageEnhance.Contrast(pil_image)
            enhanced_image = contrast_enhancer.enhance(1.1)  # Slight contrast boost
            
            # 2. Sharpness enhancement
            sharpness_enhancer = ImageEnhance.Sharpness(enhanced_image)
            enhanced_image = sharpness_enhancer.enhance(1.05)  # Slight sharpening
            
            # 3. Color enhancement
            color_enhancer = ImageEnhance.Color(enhanced_image)
            enhanced_image = color_enhancer.enhance(1.05)  # Slight color boost
            
            # Convert back to numpy array
            enhanced_array = np.array(enhanced_image)
            
            # Convert back to original data type
            if tile.dtype == np.float32:
                enhanced_array = enhanced_array.astype(np.float32) / 255.0
            
            return enhanced_array
            
        except Exception as e:
            logger.warning(f"Enhancement failed, returning original tile: {e}")
            return tile
    
    def preprocess_for_yolo(self, tile: np.ndarray) -> np.ndarray:
        """
        Preprocess tile specifically for YOLOv8 model.
        
        Args:
            tile: Input tile array
            
        Returns:
            Preprocessed tile for YOLO
        """
        # YOLO expects uint8 RGB images
        if tile.dtype == np.float32:
            tile = (tile * 255).astype(np.uint8)
        
        # Ensure RGB format
        if len(tile.shape) == 2:
            tile = cv2.cvtColor(tile, cv2.COLOR_GRAY2RGB)
        elif tile.shape[2] == 4:
            tile = cv2.cvtColor(tile, cv2.COLOR_RGBA2RGB)
        
        return tile
    
    def preprocess_for_unet(self, tile: np.ndarray, target_size: Tuple[int, int] = (256, 256)) -> np.ndarray:
        """
        Preprocess tile specifically for U-Net model.
        
        Args:
            tile: Input tile array
            target_size: Target size for U-Net input
            
        Returns:
            Preprocessed tile for U-Net
        """
        # Resize to target size
        resized_tile = cv2.resize(tile, target_size)
        
        # Normalize to 0-1 range
        if resized_tile.dtype == np.uint8:
            resized_tile = resized_tile.astype(np.float32) / 255.0
        
        # Ensure 3 channels
        if len(resized_tile.shape) == 2:
            resized_tile = np.stack([resized_tile] * 3, axis=-1)
        
        return resized_tile
    
    def preprocess_for_resnet(self, tile: np.ndarray, target_size: Tuple[int, int] = (224, 224)) -> np.ndarray:
        """
        Preprocess tile specifically for ResNet model.
        
        Args:
            tile: Input tile array
            target_size: Target size for ResNet input
            
        Returns:
            Preprocessed tile for ResNet
        """
        # Resize to target size
        resized_tile = cv2.resize(tile, target_size)
        
        # Normalize to 0-1 range
        if resized_tile.dtype == np.uint8:
            resized_tile = resized_tile.astype(np.float32) / 255.0
        
        # Ensure 3 channels
        if len(resized_tile.shape) == 2:
            resized_tile = np.stack([resized_tile] * 3, axis=-1)
        
        # Apply ImageNet normalization (optional, depends on model training)
        # mean = np.array([0.485, 0.456, 0.406])
        # std = np.array([0.229, 0.224, 0.225])
        # resized_tile = (resized_tile - mean) / std
        
        return resized_tile
    
    def calculate_tile_coordinates(
        self, 
        tile_index: int, 
        tile_size: int, 
        overlap: int,
        image_bounds: Tuple[float, float, float, float],
        image_width: int,
        image_height: int
    ) -> Tuple[float, float, float, float]:
        """
        Calculate geographic coordinates for a tile.
        
        Args:
            tile_index: Index of the tile
            tile_size: Size of the tile in pixels
            overlap: Overlap between tiles in pixels
            image_bounds: Geographic bounds of the original image (min_lon, min_lat, max_lon, max_lat)
            image_width: Width of original image in pixels
            image_height: Height of original image in pixels
            
        Returns:
            Geographic bounds of the tile (min_lon, min_lat, max_lon, max_lat)
        """
        min_lon, min_lat, max_lon, max_lat = image_bounds
        
        # Calculate pixel to coordinate ratios
        lon_per_pixel = (max_lon - min_lon) / image_width
        lat_per_pixel = (max_lat - min_lat) / image_height
        
        # Calculate step size
        step_size = tile_size - overlap
        
        # Calculate tiles per row
        tiles_per_row = (image_width - tile_size) // step_size + 1
        
        # Calculate tile position
        tile_row = tile_index // tiles_per_row
        tile_col = tile_index % tiles_per_row
        
        # Calculate pixel coordinates
        pixel_x = tile_col * step_size
        pixel_y = tile_row * step_size
        
        # Convert to geographic coordinates
        tile_min_lon = min_lon + pixel_x * lon_per_pixel
        tile_max_lon = min_lon + (pixel_x + tile_size) * lon_per_pixel
        tile_min_lat = max_lat - (pixel_y + tile_size) * lat_per_pixel  # Note: Y is flipped
        tile_max_lat = max_lat - pixel_y * lat_per_pixel
        
        return (tile_min_lon, tile_min_lat, tile_max_lon, tile_max_lat)
    
    def get_preprocessing_stats(self) -> Dict[str, Any]:
        """
        Get preprocessing statistics and configuration.
        
        Returns:
            Dictionary with preprocessing information
        """
        return {
            'supported_formats': self.supported_formats,
            'default_tile_size': self.default_tile_size,
            'default_overlap': self.default_overlap,
            'max_image_size': self.max_image_size,
            'enhancement_enabled': True,
            'normalization_enabled': True
        }