"""
Upload API endpoint for Image Library Management and Retrieval.

This module provides RESTful API endpoints for image upload operations
with file validation, processing, and error handling.
"""

import json
from typing import Dict, Any, List
from pathlib import Path

from app.services.image_service import ImageService
from app.utils.config import get_config
from app.utils.logging import get_logger, handle_exceptions, log_performance, ValidationError, StorageError

logger = get_logger(__name__)


class UploadEndpoint:
    """API endpoint handler for image upload operations."""

    def __init__(self):
        """Initialize upload endpoint."""
        self.config = get_config()
        self.image_service = ImageService()

    @handle_exceptions(logger)
    @log_performance("upload_image")
    def upload_image(self, file_data: bytes, filename: str, mime_type: str,
                   tags: List[str] = None, model: str = None) -> Dict[str, Any]:
        """Handle image upload request."""
        logger.info(f"Upload request: {filename} ({len(file_data)} bytes)")

        # Validate request
        self._validate_upload_request(file_data, filename, mime_type, tags, model)

        # Process upload
        try:
            result = self.image_service.process_upload(
                filename=filename,
                file_data=file_data,
                mime_type=mime_type,
                tags=tags,
                model=model or self.config.default_model
            )

            # Return success response
            response = {
                'status': 'success',
                'message': 'Image uploaded successfully',
                'data': result
            }

            logger.info(f"Upload successful: {result['id']}")
            return response

        except ValidationError as e:
            logger.warning(f"Upload validation failed: {e}")
            return self._create_error_response(400, "VALIDATION_ERROR", str(e), e.details)

        except StorageError as e:
            logger.error(f"Upload storage error: {e}")
            return self._create_error_response(500, "STORAGE_ERROR", str(e), e.details)

        except Exception as e:
            logger.error(f"Upload processing error: {e}")
            return self._create_error_response(500, "UPLOAD_ERROR", "Internal server error")

    @handle_exceptions(logger)
    @log_performance("upload_multiple_images")
    def upload_multiple_images(self, files_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Handle multiple image upload request."""
        if not files_data:
            return self._create_error_response(400, "NO_FILES", "No files provided")

        if len(files_data) > 10:  # Max concurrent uploads
            return self._create_error_response(413, "TOO_MANY_FILES", "Too many files in request")

        logger.info(f"Batch upload request: {len(files_data)} files")

        results = []
        errors = []

        for i, file_info in enumerate(files_data):
            try:
                result = self.upload_image(
                    file_data=file_info['data'],
                    filename=file_info['filename'],
                    mime_type=file_info['mime_type'],
                    tags=file_info.get('tags'),
                    model=file_info.get('model')
                )

                if result['status'] == 'success':
                    results.append(result['data'])
                else:
                    errors.append({
                        'filename': file_info['filename'],
                        'error': result['error']
                    })

            except Exception as e:
                logger.error(f"Batch upload failed for {file_info['filename']}: {e}")
                errors.append({
                    'filename': file_info['filename'],
                    'error': str(e)
                })

        # Create batch response
        response = {
            'status': 'completed',
            'uploaded_count': len(results),
            'failed_count': len(errors),
            'total_count': len(files_data),
            'results': results
        }

        if errors:
            response['errors'] = errors

        logger.info(f"Batch upload completed: {len(results)} successful, {len(errors)} failed")
        return response

    @handle_exceptions(logger)
    @log_performance("get_upload_status")
    def get_upload_status(self, upload_id: str) -> Dict[str, Any]:
        """Get upload status (for async uploads - placeholder)."""
        # This would be implemented with actual background processing
        # For now, return a simple status check

        response = {
            'upload_id': upload_id,
            'status': 'completed',
            'message': 'Upload processing completed',
            'timestamp': '2025-11-04T10:30:00Z'
        }

        return response

    @handle_exceptions(logger)
    @log_performance("cancel_upload")
    def cancel_upload(self, upload_id: str) -> Dict[str, Any]:
        """Cancel upload operation (placeholder)."""
        # This would be implemented with actual background processing
        response = {
            'upload_id': upload_id,
            'status': 'cancelled',
            'message': 'Upload cancelled successfully',
            'timestamp': '2025-11-04T10:30:00Z'
        }

        return response

    def _validate_upload_request(self, file_data: bytes, filename: str, mime_type: str,
                              tags: List[str], model: str) -> None:
        """Validate upload request parameters."""
        if not file_data:
            raise ValidationError("No file data provided", "file_data")

        if not filename:
            raise ValidationError("No filename provided", "filename")

        if not mime_type:
            raise ValidationError("No MIME type provided", "mime_type")

        # Validate file size
        if len(file_data) > self.config.max_image_size_mb * 1024 * 1024:
            raise ValidationError(
                f"File too large: {len(file_data)} bytes > {self.config.max_image_size_mb * 1024 * 1024} bytes",
                "file_size",
                len(file_data)
            )

        # Validate MIME type
        if not self.config.is_supported_format(mime_type):
            raise ValidationError(
                f"Unsupported file format: {mime_type}",
                "mime_type",
                mime_type
            )

        # Validate filename
        if len(filename) > 255:
            raise ValidationError(
                "Filename too long (max 255 characters)",
                "filename",
                len(filename)
            )

        # Validate tags
        if tags:
            if len(tags) > 50:
                raise ValidationError(
                    f"Too many tags (max 50): {len(tags)}",
                    "tags",
                    len(tags)
                )

            for i, tag in enumerate(tags):
                if not isinstance(tag, str):
                    raise ValidationError(
                        f"Tag at index {i} must be a string",
                        f"tags[{i}]"
                    )

                if len(tag) > 100:
                    raise ValidationError(
                        f"Tag at index {i} too long (max 100 characters)",
                        f"tags[{i}]"
                    )

        # Validate model
        if model and not self.config.is_valid_model(model):
            raise ValidationError(
                f"Invalid model: {model}",
                "model",
                model
            )

    def _create_error_response(self, status_code: int, error_code: str,
                              message: str, details: Dict[str, Any] = None) -> Dict[str, Any]:
        """Create standardized error response."""
        error_response = {
            'status': 'error',
            'error': {
                'code': error_code,
                'message': message,
                'timestamp': '2025-11-04T10:30:00Z',
                'request_id': self._generate_request_id()
            }
        }

        if details:
            error_response['error']['details'] = details

        return error_response

    def _generate_request_id(self) -> str:
        """Generate unique request ID for tracing."""
        import uuid
        return str(uuid.uuid4())

    def _format_file_size(self, size_bytes: int) -> str:
        """Format file size in human readable format."""
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        else:
            return f"{size_bytes / (1024 * 1024):.1f} MB"

    def _get_file_extension(self, mime_type: str) -> str:
        """Get file extension from MIME type."""
        mime_to_ext = {
            'image/jpeg': '.jpg',
            'image/jpg': '.jpg',
            'image/png': '.png',
            'image/gif': '.gif',
            'image/webp': '.webp'
        }
        return mime_to_ext.get(mime_type.lower(), '.jpg')

    @handle_exceptions(logger)
    @log_performance("health_check")
    def health_check(self) -> Dict[str, Any]:
        """Health check for upload service."""
        try:
            # Test database connection
            stats = self.image_service.get_statistics()

            # Test file system access
            storage_path = Path(self.config.image_storage_path)
            storage_accessible = storage_path.exists() and storage_path.is_dir()

            response = {
                'status': 'healthy' if storage_accessible else 'unhealthy',
                'timestamp': '2025-11-04T10:30:00Z',
                'service': 'upload',
                'checks': {
                    'database': 'ok',
                    'storage': 'ok' if storage_accessible else 'error',
                    'total_images': stats.get('total_images', 0)
                },
                'limits': {
                    'max_file_size_mb': self.config.max_image_size_mb,
                    'max_files_per_request': 10,
                    'supported_formats': self.config.supported_image_formats
                }
            }

            return response

        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                'status': 'unhealthy',
                'timestamp': '2025-11-04T10:30:00Z',
                'service': 'upload',
                'error': str(e)
            }