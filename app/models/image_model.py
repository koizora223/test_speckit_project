"""
Image model and data access for Image Library Management and Retrieval.

This module provides the Image entity model with validation, database
operations, and business logic for image management.
"""

import uuid
import json
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path

from utils.database import get_connection, generate_uuid, format_timestamp
from utils.config import get_config
from utils.logging import get_logger, handle_exceptions, log_performance, ImageRetrievalError, ValidationError, DatabaseError

logger = get_logger(__name__)


class ImageModel:
    """Model representing an uploaded image in the library."""

    def __init__(self, id: str = None, filename: str = None, filepath: str = None,
                 file_size: int = None, mime_type: str = None,
                 width: int = None, height: int = None,
                 upload_timestamp: str = None, model_used: str = None,
                 embedding_vector: bytes = None, embedding_dimension: int = None,
                 thumbnail_path: str = None, tags: List[str] = None):
        """Initialize Image model with provided data."""
        self.id = id or str(generate_uuid())
        self.filename = filename
        self.filepath = filepath
        self.file_size = file_size
        self.mime_type = mime_type
        self.width = width
        self.height = height
        self.upload_timestamp = upload_timestamp or format_timestamp()
        self.model_used = model_used
        self.embedding_vector = embedding_vector
        self.embedding_dimension = embedding_dimension
        self.thumbnail_path = thumbnail_path
        self.tags = tags or []

    def validate(self) -> None:
        """Validate image data against business rules."""
        config = get_config()

        if not self.filename:
            raise ValidationError("Filename is required", "filename")

        if not self.mime_type:
            raise ValidationError("MIME type is required", "mime_type")

        if not config.is_supported_format(self.mime_type):
            raise ValidationError(
                f"Unsupported format: {self.mime_type}",
                "mime_type",
                self.mime_type
            )

        if self.file_size is not None:
            max_size = config.max_image_size_mb * 1024 * 1024
            if self.file_size > max_size:
                raise ValidationError(
                    f"File too large: {self.file_size} bytes > {max_size} bytes",
                    "file_size",
                    self.file_size
                )

        if self.width is not None and self.width <= 0:
            raise ValidationError("Width must be positive", "width", self.width)

        if self.height is not None and self.height <= 0:
            raise ValidationError("Height must be positive", "height", self.height)

        if self.embedding_vector is not None and self.embedding_dimension is not None:
            if len(self.embedding_vector) != self.embedding_dimension * 4:  # 4 bytes per float32
                raise ValidationError(
                    "Embedding vector size doesn't match dimension",
                    "embedding_vector"
                )

        if self.tags is not None:
            if not isinstance(self.tags, list):
                raise ValidationError("Tags must be a list", "tags")

    def to_dict(self) -> Dict[str, Any]:
        """Convert model to dictionary representation."""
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
            'embedding_vector': self.embedding_vector,
            'embedding_dimension': self.embedding_dimension,
            'thumbnail_path': self.thumbnail_path,
            'tags': self.tags
        }

    def to_api_response(self) -> Dict[str, Any]:
        """Convert model to API response format."""
        response = self.to_dict()

        # Add computed fields
        if self.filepath:
            response['full_image_url'] = f"/api/images/{self.id}/download"

        return response

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ImageModel':
        """Create Image model from dictionary."""
        return cls(
            id=data.get('id'),
            filename=data.get('filename'),
            filepath=data.get('filepath'),
            file_size=data.get('file_size'),
            mime_type=data.get('mime_type'),
            width=data.get('width'),
            height=data.get('height'),
            upload_timestamp=data.get('upload_timestamp'),
            model_used=data.get('model_used'),
            embedding_vector=data.get('embedding_vector'),
            embedding_dimension=data.get('embedding_dimension'),
            thumbnail_path=data.get('thumbnail_path'),
            tags=data.get('tags', [])
        )

    @classmethod
    def from_database_row(cls, row) -> 'ImageModel':
        """Create Image model from database row."""
        tags = []
        if row['tags']:
            try:
                tags = json.loads(row['tags'])
            except (json.JSONDecodeError, TypeError):
                logger.warning(f"Invalid tags JSON for image {row['id']}: {row['tags']}")
                tags = []

        return cls(
            id=row['id'],
            filename=row['filename'],
            filepath=row['filepath'],
            file_size=row['file_size'],
            mime_type=row['mime_type'],
            width=row['width'],
            height=row['height'],
            upload_timestamp=row['upload_timestamp'],
            model_used=row['model_used'],
            embedding_vector=row['embedding_vector'],
            embedding_dimension=row['embedding_dimension'],
            thumbnail_path=row['thumbnail_path'],
            tags=tags
        )


class ImageRepository:
    """Repository for Image database operations."""

    def __init__(self):
        """Initialize repository."""
        self.config = get_config()

    @handle_exceptions(logger)
    @log_performance("save_image")
    def save(self, image: ImageModel) -> ImageModel:
        """Save image to database."""
        image.validate()

        with get_connection() as conn:
            try:
                cursor = conn.execute("""
                    INSERT INTO images (
                        id, filename, filepath, file_size, mime_type, width, height,
                        upload_timestamp, model_used, embedding_vector, embedding_dimension,
                        thumbnail_path, tags, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    image.id, image.filename, image.filepath, image.file_size,
                    image.mime_type, image.width, image.height, image.upload_timestamp,
                    image.model_used, image.embedding_vector, image.embedding_dimension,
                    image.thumbnail_path, json.dumps(image.tags), format_timestamp()
                ))

                conn.commit()
                logger.info(f"Image saved to database: {image.id}")
                return image

            except Exception as e:
                conn.rollback()
                logger.error(f"Failed to save image {image.id}: {e}")
                raise DatabaseError(f"Failed to save image: {e}", table="images")

    @handle_exceptions(logger)
    @log_performance("find_by_id")
    def find_by_id(self, image_id: str) -> Optional[ImageModel]:
        """Find image by ID."""
        with get_connection() as conn:
            cursor = conn.execute("""
                SELECT * FROM images WHERE id = ?
            """, (image_id,))

            row = cursor.fetchone()
            if row:
                return ImageModel.from_database_row(row)
            return None

    @handle_exceptions(logger)
    @log_performance("find_all_paginated")
    def find_all_paginated(self, page: int = 1, limit: int = 20,
                         sort_field: str = 'upload_timestamp',
                         order: str = 'desc',
                         search: str = None,
                         tags: List[str] = None,
                         model_used: str = None) -> Dict[str, Any]:
        """Find all images with pagination and filtering."""
        # Validate parameters
        if page < 1:
            raise ValidationError("Page must be >= 1", "page", page)
        if limit < 1 or limit > 100:
            raise ValidationError("Limit must be between 1 and 100", "limit", limit)

        if sort_field not in ['upload_timestamp', 'filename', 'file_size']:
            raise ValidationError(
                "Invalid sort field",
                "sort_field",
                sort_field
            )

        if order not in ['asc', 'desc']:
            raise ValidationError("Order must be 'asc' or 'desc'", "order", order)

        offset = (page - 1) * limit

        # Build query
        where_clauses = []
        params = []

        if search:
            where_clauses.append("filename LIKE ?")
            params.append(f"%{search}%")

        if model_used:
            where_clauses.append("model_used = ?")
            params.append(model_used)

        if tags:
            for tag in tags:
                where_clauses.append("tags LIKE ?")
                params.append(f"%{tag}%")

        where_clause = " AND ".join(where_clauses) if where_clauses else "1=1"
        params.extend([image_id for image_id in []])  # Add any empty params if needed

        order_clause = f"ORDER BY {sort_field} {order.upper()}"

        with get_connection() as conn:
            # Get total count
            count_query = f"SELECT COUNT(*) FROM images WHERE {where_clause}"
            cursor = conn.execute(count_query, params)
            total = cursor.fetchone()[0]

            # Get paginated results
            query = f"""
                SELECT * FROM images
                WHERE {where_clause}
                {order_clause}
                LIMIT ? OFFSET ?
            """
            all_params = params + [limit, offset]
            cursor = conn.execute(query, all_params)

            rows = cursor.fetchall()
            images = [ImageModel.from_database_row(row) for row in rows]

            total_pages = (total + limit - 1) // limit

            return {
                'images': [img.to_api_response() for img in images],
                'pagination': {
                    'page': page,
                    'limit': limit,
                    'total': total,
                    'total_pages': total_pages
                }
            }

    @handle_exceptions(logger)
    @log_performance("delete_by_id")
    def delete_by_id(self, image_id: str) -> bool:
        """Delete image by ID."""
        with get_connection() as conn:
            # Check if image exists first
            image = self.find_by_id(image_id)
            if not image:
                return False

            try:
                # Delete from database
                cursor = conn.execute("DELETE FROM images WHERE id = ?", (image_id,))
                affected_rows = cursor.rowcount
                conn.commit()

                if affected_rows > 0:
                    logger.info(f"Image deleted from database: {image_id}")

                    # Delete actual files (handled by service layer)
                    return True

                return False

            except Exception as e:
                conn.rollback()
                logger.error(f"Failed to delete image {image_id}: {e}")
                raise DatabaseError(f"Failed to delete image: {e}", table="images")

    @handle_exceptions(logger)
    @log_performance("filename_exists")
    def filename_exists(self, filename: str, exclude_id: str = None) -> bool:
        """Check if filename exists in database."""
        with get_connection() as conn:
            if exclude_id:
                cursor = conn.execute(
                    "SELECT COUNT(*) FROM images WHERE filename = ? AND id != ?",
                    (filename, exclude_id)
                )
            else:
                cursor = conn.execute(
                    "SELECT COUNT(*) FROM images WHERE filename = ?",
                    (filename,)
                )
            count = cursor.fetchone()[0]
            return count > 0

    @handle_exceptions(logger)
    @log_performance("get_statistics")
    def get_statistics(self) -> Dict[str, Any]:
        """Get database statistics."""
        with get_connection() as conn:
            # Total images
            cursor = conn.execute("SELECT COUNT(*) FROM images")
            total_images = cursor.fetchone()[0]

            # Total storage
            cursor = conn.execute("SELECT SUM(file_size) FROM images")
            total_bytes = cursor.fetchone()[0] or 0
            total_mb = total_bytes / (1024 * 1024)

            # Images by format
            cursor = conn.execute("""
                SELECT mime_type, COUNT(*)
                FROM images
                GROUP BY mime_type
            """)
            format_counts = {row[0]: row[1] for row in cursor.fetchall()}

            # Images by model
            cursor = conn.execute("""
                SELECT model_used, COUNT(*)
                FROM images
                GROUP BY model_used
            """)
            model_counts = {row[0]: row[1] for row in cursor.fetchall()}

            return {
                'total_images': total_images,
                'total_storage_mb': round(total_mb, 2),
                'format_counts': format_counts,
                'model_counts': model_counts
            }