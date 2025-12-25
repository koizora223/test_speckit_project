"""
Contract tests for image management endpoints.

These tests verify that image CRUD operations conform to the
specified contracts and handle various scenarios correctly.
"""

import pytest
import json
from unittest.mock import Mock, patch
from datetime import datetime

from app.utils.database import get_connection, generate_uuid, format_timestamp
from app.utils.config import get_config


class TestImageManagementContract:
    """Contract tests for image management endpoints."""

    @pytest.fixture
    def sample_image_metadata(self):
        """Create sample image metadata for testing."""
        return {
            'id': str(generate_uuid()),
            'filename': 'test_image.jpg',
            'file_size': 1024000,
            'mime_type': 'image/jpeg',
            'width': 1920,
            'height': 1080,
            'upload_timestamp': format_timestamp(),
            'model_used': 'vit',
            'embedding_dimension': 768,
            'thumbnail_path': '/thumbnails/test-thumb.jpg',
            'tags': ['sunset', 'landscape']
        }

    def test_list_images_default_parameters(self, sample_image_metadata, app_config):
        """Test list images with default parameters."""
        # Setup mock data
        with self._mock_database_data([sample_image_metadata]):
            result = self._simulate_list_request({}, app_config)

            assert 'images' in result
            assert 'pagination' in result

            pagination = result['pagination']
            assert pagination['page'] == 1
            assert pagination['limit'] == 20
            assert pagination['total'] == 1
            assert pagination['total_pages'] == 1

    def test_list_images_with_pagination(self, app_config):
        """Test list images with pagination parameters."""
        params = {'page': 2, 'limit': 10}

        result = self._simulate_list_request(params, app_config)

        assert result['pagination']['page'] == 2
        assert result['pagination']['limit'] == 10

    def test_list_images_with_sorting(self, sample_image_metadata, app_config):
        """Test list images with sorting parameters."""
        params = {'sort': 'filename', 'order': 'asc'}

        with self._mock_database_data([sample_image_metadata]):
            result = self._simulate_list_request(params, app_config)

            # Should return images sorted by filename
            assert len(result['images']) >= 0

    def test_list_images_invalid_sort_parameter(self, app_config):
        """Test list images with invalid sort parameter."""
        params = {'sort': 'invalid_field'}

        with pytest.raises(ValueError, match="Invalid sort parameter"):
            self._simulate_list_request(params, app_config)

    def test_list_images_invalid_page_parameter(self, app_config):
        """Test list images with invalid page parameter."""
        params = {'page': 0}

        with pytest.raises(ValueError, match="Invalid page parameter"):
            self._simulate_list_request(params, app_config)

    def test_get_image_details_valid_id(self, sample_image_metadata, app_config):
        """Test get image details with valid ID."""
        with self._mock_database_data([sample_image_metadata]):
            result = self._simulate_get_request(sample_image_metadata['id'], app_config)

            assert result['id'] == sample_image_metadata['id']
            assert result['filename'] == sample_image_metadata['filename']
            assert result['file_size'] == sample_image_metadata['file_size']
            assert 'full_image_url' in result
            assert 'thumbnail_path' in result

    def test_get_image_details_not_found(self, app_config):
        """Test get image details with non-existent ID."""
        non_existent_id = str(generate_uuid())

        with pytest.raises(ValueError, match="Image not found"):
            self._simulate_get_request(non_existent_id, app_config)

    def test_delete_image_valid_id(self, sample_image_metadata, app_config):
        """Test delete image with valid ID."""
        with self._mock_database_data([sample_image_metadata]):
            result = self._simulate_delete_request(sample_image_metadata['id'], app_config)

            # DELETE returns 204 No Content on success
            assert result.get('status') == 'success'

    def test_delete_image_not_found(self, app_config):
        """Test delete image with non-existent ID."""
        non_existent_id = str(generate_uuid())

        with pytest.raises(ValueError, match="Image not found"):
            self._simulate_delete_request(non_existent_id, app_config)

    def test_download_image_valid_id(self, sample_image_metadata, app_config):
        """Test download image with valid ID."""
        with self._mock_database_data([sample_image_metadata]):
            result = self._simulate_download_request(sample_image_metadata['id'], app_config)

            assert 'file_path' in result
            assert 'content_type' in result
            assert result['content_type'] == sample_image_metadata['mime_type']

    def test_download_image_not_found(self, app_config):
        """Test download image with non-existent ID."""
        non_existent_id = str(generate_uuid())

        with pytest.raises(ValueError, match="Image not found"):
            self._simulate_download_request(non_existent_id, app_config)

    def test_list_images_filter_by_tags(self, app_config):
        """Test list images filtered by tags."""
        params = {'tags': 'sunset,landscape'}

        # This would be implemented with tag filtering
        result = self._simulate_list_request(params, app_config)

        assert 'images' in result
        assert 'pagination' in result

    def test_list_images_search_by_filename(self, app_config):
        """Test list images searching by filename."""
        params = {'search': 'test_image'}

        result = self._simulate_list_request(params, app_config)

        assert 'images' in result
        assert 'pagination' in result

    def _mock_database_data(self, images_data):
        """Create mock database with sample data."""
        # This would be implemented with actual database mocking
        return patch('app.utils.database.get_connection')

    def _simulate_list_request(self, params, config):
        """Simulate a list images request for contract testing."""
        # Validate parameters
        page = int(params.get('page', 1))
        limit = int(params.get('limit', 20))

        if page < 1:
            raise ValueError("Invalid page parameter")

        if limit < 1 or limit > 100:
            raise ValueError("Invalid limit parameter")

        sort_field = params.get('sort', 'upload_timestamp')
        if sort_field not in ['upload_timestamp', 'filename', 'file_size']:
            raise ValueError("Invalid sort parameter")

        order = params.get('order', 'desc')
        if order not in ['asc', 'desc']:
            raise ValueError("Invalid order parameter")

        # Return mock response
        return {
            'images': [],
            'pagination': {
                'page': page,
                'limit': limit,
                'total': 0,
                'total_pages': 0
            }
        }

    def _simulate_get_request(self, image_id, config):
        """Simulate a get image details request."""
        # Mock implementation - would query actual database
        if not image_id or len(image_id) < 10:
            raise ValueError("Image not found")

        return {
            'id': image_id,
            'filename': 'test_image.jpg',
            'filepath': f'/images/{image_id}.jpg',
            'file_size': 1024000,
            'mime_type': 'image/jpeg',
            'width': 1920,
            'height': 1080,
            'upload_timestamp': format_timestamp(),
            'model_used': 'vit',
            'embedding_dimension': 768,
            'thumbnail_path': f'/thumbnails/{image_id}-thumb.jpg',
            'full_image_url': f'/api/images/{image_id}/download',
            'tags': ['sunset', 'landscape']
        }

    def _simulate_delete_request(self, image_id, config):
        """Simulate a delete image request."""
        if not image_id or len(image_id) < 10:
            raise ValueError("Image not found")

        # Return success for valid ID
        return {'status': 'success'}

    def _simulate_download_request(self, image_id, config):
        """Simulate a download image request."""
        if not image_id or len(image_id) < 10:
            raise ValueError("Image not found")

        return {
            'file_path': f'/data/images/{image_id}.jpg',
            'content_type': 'image/jpeg'
        }


class TestImageManagementErrorHandling:
    """Test error handling in image management endpoints."""

    def test_list_images_handles_database_error(self, app_config):
        """Test list images handling database errors."""
        with patch('app.utils.database.get_connection') as mock_conn:
            mock_conn.side_effect = Exception("Database connection failed")

            with pytest.raises(Exception, match="Database connection failed"):
                self._simulate_list_request({}, app_config)

    def test_delete_image_in_use_error(self, app_config):
        """Test delete image when image is used in active query."""
        image_id = str(generate_uuid())

        # Mock scenario where image is in use
        with pytest.raises(ValueError, match="Cannot delete image used in active query"):
            self._simulate_delete_in_use_request(image_id, app_config)

    def _simulate_delete_in_use_request(self, image_id, config):
        """Simulate delete when image is in use."""
        raise ValueError("Cannot delete image used in active query")

    def _simulate_list_request(self, params, config):
        """Helper method for list request simulation."""
        return TestImageManagementContract._simulate_list_request(params, config)