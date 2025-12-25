"""
Image service for Image Library Management and Retrieval.

This module provides high-level image operations including file handling,
thumbnail generation, and embedding creation using computer vision models.
"""

import io
import hashlib
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from PIL import Image as PILImage
import numpy as np

from models.image_model import ImageModel, ImageRepository
from models.entities import ImageEntity
from models.model_manager import ModelManager
from utils.config import get_config
from utils.logging import get_logger, handle_exceptions, log_performance, ValidationError, StorageError, ModelError

logger = get_logger(__name__)


class ImageService:
    """Service for image processing and management operations."""

    def __init__(self, model_manager: Optional[ModelManager] = None):
        """Initialize image service."""
        self.config = get_config()
        self.repository = ImageRepository()
        self.model_manager = model_manager or ModelManager()

    @handle_exceptions(logger)
    @log_performance("process_upload")
    def process_upload(self, filename: str, file_data: bytes, mime_type: str,
                    tags: List[str] = None, model: str = None) -> Dict[str, Any]:
        """Process uploaded image file and store in library."""
        logger.info(f"Processing upload: {filename} ({len(file_data)} bytes)")

        # Validate inputs
        self._validate_upload_input(filename, file_data, mime_type, tags, model)

        # Check for duplicate filename
        if self.repository.filename_exists(filename):
            filename = self._generate_unique_filename(filename)

        # Generate unique ID
        import uuid
        image_id = str(uuid.uuid4())

        try:
            # Process image
            image_info = self._process_image_data(file_data, image_id)

            # Generate thumbnail
            thumbnail_path = self._generate_thumbnail(file_data, image_id, mime_type)

            # Generate embedding (will be implemented with model manager)
            embedding_data = self._generate_embedding(file_data, model or self.config.default_model)

            # Create image model
            image_model = ImageModel(
                id=image_id,
                filename=filename,
                filepath=f"{self.config.image_storage_path}/{image_id}.jpg",
                file_size=len(file_data),
                mime_type=mime_type,
                width=image_info['width'],
                height=image_info['height'],
                model_used=model or self.config.default_model,
                embedding_vector=embedding_data['vector'],
                embedding_dimension=embedding_data['dimension'],
                thumbnail_path=thumbnail_path,
                tags=tags or []
            )

            # Save to database
            saved_image = self.repository.save(image_model)

            # Store actual files
            self._store_image_file(file_data, image_id, image_info['format'])
            self._store_thumbnail_file(thumbnail_path, image_id)

            logger.info(f"Upload processed successfully: {image_id}")
            return saved_image.to_api_response()

        except Exception as e:
            logger.error(f"Upload processing failed: {e}")
            # Cleanup any partial files
            self._cleanup_partial_files(image_id)
            raise

    def add_image(self, file_path: str, tags: List[str] = None, model: str = None) -> Dict[str, Any]:
        """Add an image from a local file path."""
        logger.info(f"Adding image from path: {file_path}")
        
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        filename = path.name
        
        import mimetypes
        mime_type, _ = mimetypes.guess_type(path)
        if not mime_type or not mime_type.startswith('image'):
            raise ValueError(f"Unsupported file type: {mime_type}")

        with open(path, 'rb') as f:
            file_data = f.read()
            
        return self.process_upload(
            filename=filename,
            file_data=file_data,
            mime_type=mime_type,
            tags=tags,
            model=model
        )

    @handle_exceptions(logger)
    @log_performance("get_image")
    def get_image(self, image_id: str) -> Optional[Dict[str, Any]]:
        """Get image details by ID."""
        image_model = self.repository.find_by_id(image_id)
        if image_model:
            return image_model.to_api_response()
        return None

    @handle_exceptions(logger)
    @log_performance("list_images")
    def list_images(self, page: int = 1, limit: int = 20,
                  sort_field: str = 'upload_timestamp', order: str = 'desc',
                  search: str = None, tags: List[str] = None) -> Dict[str, Any]:
        """List images with pagination and filtering."""
        return self.repository.find_all_paginated(
            page=page, limit=limit, sort_field=sort_field,
            order=order, search=search, tags=tags
        )

    @handle_exceptions(logger)
    @log_performance("delete_image")
    def delete_image(self, image_id: str) -> bool:
        """Delete image from library."""
        logger.info(f"Deleting image: {image_id}")

        # Get image info for file cleanup
        image_model = self.repository.find_by_id(image_id)
        if not image_model:
            logger.warning(f"Image not found for deletion: {image_id}")
            return False

        try:
            # Delete from database first
            success = self.repository.delete_by_id(image_id)

            if success:
                # Delete physical files
                self._delete_image_files(image_model)
                logger.info(f"Image deleted successfully: {image_id}")

            return success

        except Exception as e:
            logger.error(f"Image deletion failed: {e}")
            raise

    @handle_exceptions(logger)
    @log_performance("get_image_file")
    def get_image_file(self, image_id: str) -> Optional[Dict[str, Any]]:
        """Get image file data for download."""
        image_model = self.repository.find_by_id(image_id)
        if not image_model:
            return None

        image_path = Path(image_model.filepath)
        if not image_path.exists():
            logger.error(f"Image file not found: {image_path}")
            return None

        try:
            with open(image_path, 'rb') as f:
                file_data = f.read()

            return {
                'data': file_data,
                'content_type': image_model.mime_type,
                'filename': image_model.filename
            }
        except Exception as e:
            logger.error(f"Failed to read image file: {e}")
            raise StorageError(f"Failed to read image file: {e}", str(image_path), "read")

    @handle_exceptions(logger)
    @log_performance("get_statistics")
    def get_statistics(self) -> Dict[str, Any]:
        """Get image library statistics."""
        return self.repository.get_statistics()

    def _validate_upload_input(self, filename: str, file_data: bytes, mime_type: str,
                             tags: List[str], model: str) -> None:
        """Validate upload input parameters."""
        if not filename:
            raise ValidationError("Filename is required")

        if not file_data:
            raise ValidationError("File data is required")

        if len(file_data) > self.config.max_image_size_mb * 1024 * 1024:
            raise ValidationError(
                f"File too large: {len(file_data)} bytes > {self.config.max_image_size_mb * 1024 * 1024} bytes"
            )

        if not self.config.is_supported_format(mime_type):
            raise ValidationError(f"Unsupported file format: {mime_type}")

        if model and not self.config.is_valid_model(model):
            raise ValidationError(f"Invalid model: {model}")

        if tags and len(tags) > 50:
            raise ValidationError("Too many tags (max 50)")

    def _process_image_data(self, file_data: bytes, image_id: str) -> Dict[str, Any]:
        """Process image data and extract metadata."""
        try:
            # Load image with PIL
            img = PILImage.open(io.BytesIO(file_data))

            # Convert to RGB if necessary
            if img.mode not in ['RGB', 'RGBA']:
                img = img.convert('RGB')

            # Get image dimensions
            width, height = img.size

            # Determine format
            format_type = img.format or 'JPEG'

            logger.debug(f"Image processed: {width}x{height}, format: {format_type}")

            return {
                'width': width,
                'height': height,
                'format': format_type,
                'mode': img.mode
            }

        except Exception as e:
            raise ValidationError(f"Invalid image file: {e}")

    def _generate_thumbnail(self, file_data: bytes, image_id: str, mime_type: str) -> str:
        """Generate thumbnail for uploaded image."""
        try:
            # Load image
            img = PILImage.open(io.BytesIO(file_data))

            # Convert to RGB if necessary
            if img.mode not in ['RGB', 'RGBA']:
                img = img.convert('RGB')

            # Get thumbnail size from config
            thumb_width, thumb_height = self.config.thumbnail_size

            # Create thumbnail
            img.thumbnail((thumb_width, thumb_height), PILImage.Resampling.LANCZOS)

            # Save thumbnail
            thumbnail_filename = f"{image_id}-thumb.jpg"
            thumbnail_path = f"{self.config.thumbnail_path}/{thumbnail_filename}"

            # Ensure directory exists
            Path(thumbnail_path).parent.mkdir(parents=True, exist_ok=True)

            img.save(thumbnail_path, 'JPEG', quality=85)

            logger.debug(f"Thumbnail generated: {thumbnail_path}")
            return thumbnail_path

        except Exception as e:
            raise StorageError(f"Failed to generate thumbnail: {e}", thumbnail_path, "thumbnail")

    def _generate_embedding(self, file_data: bytes, model_name: str) -> Dict[str, Any]:
        """Generate embedding vector for image using specified model."""
        try:
            logger.info(f"Generating embedding with model: {model_name}")
            
            # Use ModelManager to get the actual embedding
            embedding_vector = self.model_manager.generate_embedding(file_data, model_name)
            
            # Convert to bytes for storage
            embedding_bytes = embedding_vector.tobytes()
            dimension = embedding_vector.shape[0]

            logger.debug(f"Embedding generated: {dimension}D model {model_name}")

            return {
                'vector': embedding_bytes,
                'dimension': dimension,
                'model': model_name
            }

        except Exception as e:
            raise ModelError(f"Failed to generate embedding: {e}", model_name, "embedding")

    def _store_image_file(self, file_data: bytes, image_id: str, format_type: str) -> None:
        """Store the actual image file."""
        try:
            # Ensure directory exists
            storage_path = Path(self.config.image_storage_path)
            storage_path.mkdir(parents=True, exist_ok=True)

            # Determine file extension
            if format_type.upper() == 'JPEG':
                ext = '.jpg'
            elif format_type.upper() == 'PNG':
                ext = '.png'
            elif format_type.upper() == 'GIF':
                ext = '.gif'
            elif format_type.upper() == 'WEBP':
                ext = '.webp'
            else:
                ext = '.jpg'  # default

            # Store file
            file_path = storage_path / f"{image_id}{ext}"
            with open(file_path, 'wb') as f:
                f.write(file_data)

            logger.debug(f"Image file stored: {file_path}")

        except Exception as e:
            raise StorageError(f"Failed to store image file: {e}", str(file_path), "write")

    def _store_thumbnail_file(self, thumbnail_path: str, image_id: str) -> None:
        """Store the thumbnail file (placeholder - generated in place)."""
        # Thumbnail is already saved by _generate_thumbnail
        logger.debug(f"Thumbnail stored: {thumbnail_path}")

    def _delete_image_files(self, image_model: ImageModel) -> None:
        """Delete physical files associated with image."""
        files_to_delete = []

        # Add main image file
        if image_model.filepath:
            files_to_delete.append(Path(image_model.filepath))

        # Add thumbnail file
        if image_model.thumbnail_path:
            files_to_delete.append(Path(image_model.thumbnail_path))

        for file_path in files_to_delete:
            try:
                if file_path.exists():
                    file_path.unlink()
                    logger.debug(f"Deleted file: {file_path}")
            except Exception as e:
                logger.error(f"Failed to delete file {file_path}: {e}")

    def _cleanup_partial_files(self, image_id: str) -> None:
        """Clean up partial files from failed upload."""
        patterns = [
            f"{self.config.image_storage_path}/{image_id}.*",
            f"{self.config.thumbnail_path}/{image_id}*"
        ]

        for pattern in patterns:
            try:
                from glob import glob
                for file_path in glob(pattern):
                    Path(file_path).unlink(missing_ok=True)
                    logger.debug(f"Cleaned up partial file: {file_path}")
            except Exception as e:
                logger.warning(f"Failed to cleanup partial files: {e}")

    def _generate_unique_filename(self, filename: str) -> str:
        """Generate unique filename by adding suffix."""
        name, ext = Path(filename).stem, Path(filename).suffix
        counter = 1

        while self.repository.filename_exists(f"{name}_{counter}{ext}"):
            counter += 1

        unique_filename = f"{name}_{counter}{ext}"
        logger.info(f"Generated unique filename: {unique_filename}")
        return unique_filename