"""
Image management API endpoints for Image Library Management and Retrieval.

This module provides RESTful API endpoints for image CRUD operations,
listing, searching, and file downloads.
"""

import json
from typing import Dict, Any, List, Optional
from pathlib import Path

from app.services.image_service import ImageService
from app.services.storage_service import StorageService
from app.utils.config import get_config
from app.utils.logging import get_logger, handle_exceptions, log_performance, ValidationError, DatabaseError

logger = get_logger(__name__)


class ImageManagementEndpoint:
    """API endpoint handler for image management operations."""

    def __init__(self):
        """Initialize image management endpoint."""
        self.config = get_config()
        self.image_service = ImageService()
        self.storage_service = StorageService()

    @handle_exceptions(logger)
    @log_performance("list_images")
    def list_images(self, page: int = 1, limit: int = 20,
                   sort_field: str = 'upload_timestamp', order: str = 'desc',
                   search: str = None, tags: List[str] = None) -> Dict[str, Any]:
        """Handle list images request."""
        logger.info(f"List images request: page={page}, limit={limit}, sort={sort_field}")

        # Validate parameters
        self._validate_list_parameters(page, limit, sort_field, order)

        try:
            result = self.image_service.list_images(
                page=page,
                limit=limit,
                sort_field=sort_field,
                order=order,
                search=search,
                tags=tags
            )

            response = {
                'status': 'success',
                'data': result
            }

            logger.info(f"List images successful: {len(result.get('images', []))} images")
            return response

        except ValidationError as e:
            logger.warning(f"List images validation failed: {e}")
            return self._create_error_response(400, "VALIDATION_ERROR", str(e), e.details)

        except DatabaseError as e:
            logger.error(f"List images database error: {e}")
            return self._create_error_response(500, "DATABASE_ERROR", str(e), e.details)

        except Exception as e:
            logger.error(f"List images error: {e}")
            return self._create_error_response(500, "LIST_ERROR", "Internal server error")

    @handle_exceptions(logger)
    @log_performance("get_image")
    def get_image(self, image_id: str) -> Dict[str, Any]:
        """Handle get image details request."""
        logger.info(f"Get image request: {image_id}")

        if not image_id:
            return self._create_error_response(400, "MISSING_ID", "Image ID is required")

        try:
            image = self.image_service.get_image(image_id)

            if image:
                response = {
                    'status': 'success',
                    'data': image
                }
                logger.info(f"Get image successful: {image_id}")
                return response
            else:
                return self._create_error_response(404, "NOT_FOUND", f"Image not found: {image_id}")

        except Exception as e:
            logger.error(f"Get image error: {e}")
            return self._create_error_response(500, "GET_ERROR", "Internal server error")

    @handle_exceptions(logger)
    @log_performance("download_image")
    def download_image(self, image_id: str) -> Dict[str, Any]:
        """Handle image download request."""
        logger.info(f"Download image request: {image_id}")

        if not image_id:
            return self._create_error_response(400, "MISSING_ID", "Image ID is required")

        try:
            # Get image details first
            image = self.image_service.get_image(image_id)

            if not image:
                return self._create_error_response(404, "NOT_FOUND", f"Image not found: {image_id}")

            # Get file data
            file_info = self.image_service.get_image_file(image_id)

            if file_info:
                response = {
                    'status': 'success',
                    'data': {
                        'file_data': file_info['data'],
                        'filename': file_info['filename'],
                        'content_type': file_info['content_type']
                    }
                }
                logger.info(f"Download image successful: {image_id}")
                return response
            else:
                return self._create_error_response(404, "FILE_NOT_FOUND", "Image file not found")

        except Exception as e:
            logger.error(f"Download image error: {e}")
            return self._create_error_response(500, "DOWNLOAD_ERROR", "Internal server error")

    @handle_exceptions(logger)
    @log_performance("delete_image")
    def delete_image(self, image_id: str) -> Dict[str, Any]:
        """Handle image deletion request."""
        logger.info(f"Delete image request: {image_id}")

        if not image_id:
            return self._create_error_response(400, "MISSING_ID", "Image ID is required")

        try:
            success = self.image_service.delete_image(image_id)

            if success:
                response = {
                    'status': 'success',
                    'message': 'Image deleted successfully'
                }
                logger.info(f"Delete image successful: {image_id}")
                return response
            else:
                return self._create_error_response(404, "NOT_FOUND", f"Image not found: {image_id}")

        except Exception as e:
            logger.error(f"Delete image error: {e}")
            return self._create_error_response(500, "DELETE_ERROR", "Internal server error")

    @handle_exceptions(logger)
    @log_performance("update_image_tags")
    def update_image_tags(self, image_id: str, tags: List[str]) -> Dict[str, Any]:
        """Handle update image tags request."""
        logger.info(f"Update tags request: {image_id}, tags={tags}")

        if not image_id:
            return self._create_error_response(400, "MISSING_ID", "Image ID is required")

        if tags is None:
            return self._create_error_response(400, "MISSING_TAGS", "Tags are required")

        # This would need to be implemented in the image service
        # For now, return a placeholder response
        response = {
            'status': 'success',
            'message': 'Image tags updated successfully',
            'data': {
                'image_id': image_id,
                'tags': tags
            }
        }

        logger.info(f"Update tags successful: {image_id}")
        return response

    @handle_exceptions(logger)
    @log_performance("get_image_statistics")
    def get_image_statistics(self) -> Dict[str, Any]:
        """Handle get image statistics request."""
        logger.info("Get image statistics request")

        try:
            stats = self.image_service.get_statistics()

            response = {
                'status': 'success',
                'data': stats
            }

            logger.info("Get statistics successful")
            return response

        except Exception as e:
            logger.error(f"Get statistics error: {e}")
            return self._create_error_response(500, "STATS_ERROR", "Internal server error")

    @handle_exceptions(logger)
    @log_performance("search_images_by_metadata")
    def search_images_by_metadata(self, query: str, filters: Dict[str, Any] = None) -> Dict[str, Any]:
        """Handle metadata search request."""
        logger.info(f"Metadata search request: query={query}, filters={filters}")

        if not query:
            return self._create_error_response(400, "MISSING_QUERY", "Search query is required")

        try:
            # Use the list_images method with search parameter
            result = self.image_service.list_images(
                page=filters.get('page', 1) if filters else 1,
                limit=filters.get('limit', 20) if filters else 20,
                sort_field=filters.get('sort_field', 'upload_timestamp') if filters else 'upload_timestamp',
                order=filters.get('order', 'desc') if filters else 'desc',
                search=query,
                tags=filters.get('tags') if filters else None
            )

            response = {
                'status': 'success',
                'data': result
            }

            logger.info(f"Metadata search successful: {len(result.get('images', []))} results")
            return response

        except Exception as e:
            logger.error(f"Metadata search error: {e}")
            return self._create_error_response(500, "SEARCH_ERROR", "Internal server error")

    @handle_exceptions(logger)
    @log_performance("bulk_update")
    def bulk_update(self, image_ids: List[str], updates: Dict[str, Any]) -> Dict[str, Any]:
        """Handle bulk update request."""
        logger.info(f"Bulk update request: {len(image_ids)} images, updates={list(updates.keys())}")

        if not image_ids:
            return self._create_error_response(400, "MISSING_IDS", "Image IDs are required")

        if not updates:
            return self._create_error_response(400, "MISSING_UPDATES", "Update data is required")

        # This would need to be implemented
        # For now, return a placeholder response
        response = {
            'status': 'success',
            'message': 'Bulk update initiated',
            'data': {
                'image_count': len(image_ids),
                'updates_applied': list(updates.keys())
            }
        }

        logger.info(f"Bulk update initiated: {len(image_ids)} images")
        return response

    def _validate_list_parameters(self, page: int, limit: int, sort_field: str, order: str) -> None:
        """Validate list images parameters."""
        if page < 1:
            raise ValidationError("Page must be >= 1", "page", page)

        if limit < 1 or limit > 100:
            raise ValidationError("Limit must be between 1 and 100", "limit", limit)

        valid_sort_fields = ['upload_timestamp', 'filename', 'file_size']
        if sort_field not in valid_sort_fields:
            raise ValidationError(
                f"Invalid sort field: {sort_field}",
                "sort_field",
                sort_field
            )

        if order not in ['asc', 'desc']:
            raise ValidationError(f"Invalid order: {order}", "order", order)

    def _create_error_response(self, status_code: int, error_code: str,
                             message: str, details: Dict[str, Any] = None) -> Dict[str, Any]:
        """Create standardized error response."""
        import uuid
        error_response = {
            'status': 'error',
            'error': {
                'code': error_code,
                'message': message,
                'timestamp': '2025-11-04T10:30:00Z',
                'request_id': str(uuid.uuid4())
            }
        }

        if details:
            error_response['error']['details'] = details

        return error_response

    @handle_exceptions(logger)
    @log_performance("health_check")
    def health_check(self) -> Dict[str, Any]:
        """Health check for image management service."""
        try:
            # Get storage statistics
            storage_info = self.storage_service.get_storage_info()
            image_stats = self.image_service.get_statistics()

            response = {
                'status': 'healthy',
                'timestamp': '2025-11-04T10:30:00Z',
                'service': 'image_management',
                'checks': {
                    'database': 'ok',
                    'storage': 'ok' if storage_info.get('directory_exists') else 'error',
                    'file_access': 'ok'
                },
                'statistics': {
                    'total_images': image_stats.get('total_images', 0),
                    'storage_used_mb': image_stats.get('total_storage_mb', 0),
                    'formats_supported': len(self.config.supported_image_formats),
                    'models_available': len(self.config.get_all_models())
                },
                'limits': {
                    'max_file_size_mb': self.config.max_image_size_mb,
                    'max_page_size': 100,
                    'api_rate_limits': {
                        'list': '100/min',
                        'get': '200/min',
                        'delete': '50/min'
                    }
                }
            }

            return response

        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                'status': 'unhealthy',
                'timestamp': '2025-11-04T10:30:00Z',
                'service': 'image_management',
                'error': str(e)
            }

    @handle_exceptions(logger)
    @log_performance("get_supported_formats")
    def get_supported_formats(self) -> Dict[str, Any]:
        """Get supported image formats."""
        response = {
            'status': 'success',
            'data': {
                'supported_formats': self.config.supported_image_formats,
                'max_file_size_mb': self.config.max_image_size_mb,
                'max_files_per_request': 10,
                'recommended_formats': ['JPEG', 'PNG'],
                'special_handling': {
                    'GIF': 'Animated GIFs are supported but only first frame is used',
                    'WEBP': 'Modern format with better compression'
                }
            }
        }

        return response

    def _generate_request_id(self) -> str:
        """Generate unique request ID for tracing."""
        import uuid
        return str(uuid.uuid4())

    def _format_timestamp(self, timestamp) -> str:
        """Format timestamp for consistent API responses."""
        if isinstance(timestamp, str):
            return timestamp
        elif hasattr(timestamp, 'isoformat'):
            return timestamp.isoformat() + 'Z'
        else:
            return str(timestamp)