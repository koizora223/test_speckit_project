"""
Entity definitions and validation for Image Library Management and Retrieval.

This module provides entity classes with business logic validation
for the core data models in the system.
"""

import json
import re
from typing import Dict, List, Any, Optional, Union
from datetime import datetime

from utils.logging import get_logger, ValidationError

logger = get_logger(__name__)


class ImageEntity:
    """Entity representing an uploaded image with full validation."""

    # Supported MIME types
    SUPPORTED_MIME_TYPES = {
        'image/jpeg',
        'image/jpg',
        'image/png',
        'image/gif',
        'image/webp'
    }

    # Validation patterns
    UUID_PATTERN = re.compile(
        r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
        re.IGNORECASE
    )

    def __init__(self, id: str, filename: str, filepath: str, file_size: int,
                 mime_type: str, width: int, height: int,
                 upload_timestamp: Union[str, datetime], model_used: str,
                 embedding_vector: Optional[bytes] = None,
                 embedding_dimension: Optional[int] = None,
                 thumbnail_path: Optional[str] = None,
                 tags: Optional[List[str]] = None):
        """Initialize Image entity with validation."""
        self.id = id
        self.filename = filename
        self.filepath = filepath
        self.file_size = file_size
        self.mime_type = mime_type
        self.width = width
        self.height = height
        self.upload_timestamp = upload_timestamp
        self.model_used = model_used
        self.embedding_vector = embedding_vector
        self.embedding_dimension = embedding_dimension
        self.thumbnail_path = thumbnail_path
        self.tags = tags or []

        # Validate on initialization
        self.validate()

    def validate(self) -> None:
        """Validate all entity fields."""
        self._validate_id()
        self._validate_filename()
        self._validate_file_attributes()
        self._validate_dimensions()
        self._validate_mime_type()
        self._validate_model_used()
        self._validate_embedding()
        self._validate_tags()
        self._validate_timestamp()

    def _validate_id(self) -> None:
        """Validate ID is a valid UUID."""
        if not self.id:
            raise ValidationError("Image ID is required", "id")

        if not isinstance(self.id, str):
            raise ValidationError("Image ID must be a string", "id", self.id)

        if not self.UUID_PATTERN.match(self.id):
            raise ValidationError(
                f"Invalid UUID format: {self.id}",
                "id",
                self.id
            )

    def _validate_filename(self) -> None:
        """Validate filename."""
        if not self.filename:
            raise ValidationError("Filename is required", "filename")

        if not isinstance(self.filename, str):
            raise ValidationError("Filename must be a string", "filename", self.filename)

        if len(self.filename) > 255:
            raise ValidationError(
                "Filename too long (max 255 characters)",
                "filename",
                len(self.filename)
            )

        # Check for invalid characters
        invalid_chars = ['<', '>', ':', '"', '|', '?', '*', '\0']
        for char in invalid_chars:
            if char in self.filename:
                raise ValidationError(
                    f"Filename contains invalid character: {char}",
                    "filename",
                    self.filename
                )

    def _validate_file_attributes(self) -> None:
        """Validate file-related attributes."""
        if self.file_size is None:
            raise ValidationError("File size is required", "file_size")

        if not isinstance(self.file_size, int):
            raise ValidationError(
                "File size must be an integer",
                "file_size",
                self.file_size
            )

        if self.file_size < 0:
            raise ValidationError(
                "File size cannot be negative",
                "file_size",
                self.file_size
            )

        if not self.filepath:
            raise ValidationError("File path is required", "filepath")

        if not isinstance(self.filepath, str):
            raise ValidationError(
                "File path must be a string",
                "filepath",
                self.filepath
            )

    def _validate_dimensions(self) -> None:
        """Validate image dimensions."""
        if self.width is None:
            raise ValidationError("Width is required", "width")

        if not isinstance(self.width, int):
            raise ValidationError("Width must be an integer", "width", self.width)

        if self.width <= 0:
            raise ValidationError(
                "Width must be positive",
                "width",
                self.width
            )

        if self.width > 100000:  # Arbitrary large limit
            raise ValidationError(
                "Width too large (max 100,000 pixels)",
                "width",
                self.width
            )

        if self.height is None:
            raise ValidationError("Height is required", "height")

        if not isinstance(self.height, int):
            raise ValidationError("Height must be an integer", "height", self.height)

        if self.height <= 0:
            raise ValidationError(
                "Height must be positive",
                "height",
                self.height
            )

        if self.height > 100000:  # Arbitrary large limit
            raise ValidationError(
                "Height too large (max 100,000 pixels)",
                "height",
                self.height
            )

    def _validate_mime_type(self) -> None:
        """Validate MIME type."""
        if not self.mime_type:
            raise ValidationError("MIME type is required", "mime_type")

        if not isinstance(self.mime_type, str):
            raise ValidationError(
                "MIME type must be a string",
                "mime_type",
                self.mime_type
            )

        normalized_type = self.mime_type.lower().strip()
        if normalized_type not in self.SUPPORTED_MIME_TYPES:
            raise ValidationError(
                f"Unsupported MIME type: {normalized_type}",
                "mime_type",
                normalized_type
            )

        # Update normalized MIME type
        self.mime_type = normalized_type

    def _validate_model_used(self) -> None:
        """Validate model used field."""
        if not self.model_used:
            raise ValidationError("Model used is required", "model_used")

        if not isinstance(self.model_used, str):
            raise ValidationError(
                "Model used must be a string",
                "model_used",
                self.model_used
            )

        valid_models = ['vit', 'resnet']  # Should come from config
        if self.model_used not in valid_models:
            raise ValidationError(
                f"Invalid model: {self.model_used}",
                "model_used",
                self.model_used
            )

    def _validate_embedding(self) -> None:
        """Validate embedding vector and dimension."""
        if self.embedding_vector is not None and self.embedding_dimension is None:
            raise ValidationError(
                "Embedding dimension required when vector is provided",
                "embedding_dimension"
            )

        if self.embedding_dimension is not None and self.embedding_vector is None:
            raise ValidationError(
                "Embedding vector required when dimension is provided",
                "embedding_vector"
            )

        if self.embedding_dimension is not None:
            if not isinstance(self.embedding_dimension, int):
                raise ValidationError(
                    "Embedding dimension must be an integer",
                    "embedding_dimension",
                    self.embedding_dimension
                )

            if self.embedding_dimension <= 0:
                raise ValidationError(
                    "Embedding dimension must be positive",
                    "embedding_dimension",
                    self.embedding_dimension
                )

            if self.embedding_dimension > 10000:  # Arbitrary large limit
                raise ValidationError(
                    "Embedding dimension too large",
                    "embedding_dimension",
                    self.embedding_dimension
                )

        if self.embedding_vector is not None:
            if not isinstance(self.embedding_vector, bytes):
                raise ValidationError(
                    "Embedding vector must be bytes",
                    "embedding_vector"
                )

            expected_size = self.embedding_dimension * 4  # 4 bytes per float32
            if len(self.embedding_vector) != expected_size:
                raise ValidationError(
                    f"Embedding vector size mismatch: expected {expected_size}, got {len(self.embedding_vector)}",
                    "embedding_vector"
                )

    def _validate_tags(self) -> None:
        """Validate tags array."""
        if self.tags is None:
            return

        if not isinstance(self.tags, list):
            raise ValidationError("Tags must be a list", "tags", self.tags)

        for i, tag in enumerate(self.tags):
            if not isinstance(tag, str):
                raise ValidationError(
                    f"Tag at index {i} must be a string",
                    f"tags[{i}]",
                    tag
                )

            if len(tag) > 100:
                raise ValidationError(
                    f"Tag at index {i} too long (max 100 characters)",
                    f"tags[{i}]",
                    tag
                )

            if len(tag.strip()) == 0:
                raise ValidationError(
                    f"Tag at index {i} cannot be empty",
                    f"tags[{i}]",
                    tag
                )

        # Remove duplicates
        self.tags = list(dict.fromkeys(self.tags))  # Preserve order, remove duplicates

        # Limit number of tags
        if len(self.tags) > 50:
            raise ValidationError(
                f"Too many tags (max 50), got {len(self.tags)}",
                "tags",
                len(self.tags)
            )

    def _validate_timestamp(self) -> None:
        """Validate upload timestamp."""
        if not self.upload_timestamp:
            raise ValidationError("Upload timestamp is required", "upload_timestamp")

        if isinstance(self.upload_timestamp, str):
            try:
                # Parse ISO 8601 with Z timezone indicator
                if self.upload_timestamp.endswith('Z'):
                    timestamp_str = self.upload_timestamp[:-1] + '+00:00'
                else:
                    timestamp_str = self.upload_timestamp

                datetime.fromisoformat(timestamp_str)
            except ValueError as e:
                raise ValidationError(
                    f"Invalid timestamp format: {self.upload_timestamp}",
                    "upload_timestamp"
                )
        elif isinstance(self.upload_timestamp, datetime):
            # Check reasonable date range (not too far in future or past)
            now = datetime.utcnow()
            year_2000 = datetime(2000, 1, 1)
            year_2100 = datetime(2100, 1, 1)

            if self.upload_timestamp < year_2000 or self.upload_timestamp > year_2100:
                raise ValidationError(
                    f"Timestamp out of reasonable range: {self.upload_timestamp}",
                    "upload_timestamp"
                )
        else:
            raise ValidationError(
                "Upload timestamp must be string or datetime",
                "upload_timestamp",
                type(self.upload_timestamp)
            )

    def to_dict(self) -> Dict[str, Any]:
        """Convert entity to dictionary representation."""
        return {
            'id': self.id,
            'filename': self.filename,
            'filepath': self.filepath,
            'file_size': self.file_size,
            'mime_type': self.mime_type,
            'width': self.width,
            'height': self.height,
            'upload_timestamp': self.upload_timestamp,
            'model_used': self.model_used,
            'embedding_dimension': self.embedding_dimension,
            'thumbnail_path': self.thumbnail_path,
            'tags': self.tags
        }

    def to_api_response(self) -> Dict[str, Any]:
        """Convert entity to API response format."""
        response = self.to_dict()

        # Add computed fields
        if self.filepath:
            response['full_image_url'] = f"/api/images/{self.id}/download"

        # Remove sensitive fields
        response.pop('filepath', None)
        response.pop('embedding_vector', None)

        return response

    @property
    def aspect_ratio(self) -> float:
        """Calculate aspect ratio."""
        if self.height == 0:
            return 0.0
        return self.width / self.height

    @property
    def megapixels(self) -> float:
        """Calculate megapixels."""
        return (self.width * self.height) / 1000000

    @property
    def file_size_mb(self) -> float:
        """Get file size in megabytes."""
        return self.file_size / (1024 * 1024)

    @property
    def is_landscape(self) -> bool:
        """Check if image is landscape orientation."""
        return self.width > self.height

    @property
    def is_portrait(self) -> bool:
        """Check if image is portrait orientation."""
        return self.height > self.width

    @property
    def is_square(self) -> bool:
        """Check if image is square."""
        return self.width == self.height