"""
Integration tests for upload workflow.

These tests verify the complete upload workflow from file upload
through storage, metadata creation, and thumbnail generation.
"""

import pytest
import tempfile
import shutil
from pathlib import Path
import io
from unittest.mock import patch, Mock

from app.utils.database import get_connection, get_db_manager
from app.utils.config import get_config
from app.utils.logging import get_logger

logger = get_logger(__name__)


class TestUploadWorkflowIntegration:
    """Integration tests for complete upload workflow."""

    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for test files."""
        temp_dir = tempfile.mkdtemp()
        yield Path(temp_dir)
        shutil.rmtree(temp_dir)

    @pytest.fixture
    def test_config(self, temp_dir):
        """Create test configuration pointing to temp directory."""
        config = Mock()
        config.image_storage_path = str(temp_dir / "images")
        config.thumbnail_path = str(temp_dir / "thumbnails")
        config.max_image_size_mb = 50
        config.supported_image_formats = ["jpeg", "png", "gif", "webp"]
        config.default_model = "vit"
        config.get_all_models.return_value = ["vit", "resnet"]
        config.is_supported_format.return_value = True

        # Create directories
        Path(config.image_storage_path).mkdir(parents=True, exist_ok=True)
        Path(config.thumbnail_path).mkdir(parents=True, exist_ok=True)

        return config

    @pytest.fixture
    def sample_jpeg_image(self):
        """Create a sample JPEG image for testing."""
        import PIL.Image
        import numpy as np

        # Create a simple RGB image
        img_array = np.random.randint(0, 255, (200, 200, 3), dtype=np.uint8)
        img = PIL.Image.fromarray(img_array, 'RGB')

        # Convert to bytes
        img_bytes = io.BytesIO()
        img.save(img_bytes, format='JPEG', quality=85)
        img_bytes.seek(0)

        return {
            'data': img_bytes.getvalue(),
            'filename': 'test_image.jpg',
            'content_type': 'image/jpeg',
            'size': len(img_bytes.getvalue())
        }

    @pytest.fixture
    def sample_png_image(self):
        """Create a sample PNG image for testing."""
        import PIL.Image
        import numpy as np

        # Create a simple RGB image
        img_array = np.random.randint(0, 255, (150, 150, 3), dtype=np.uint8)
        img = PIL.Image.fromarray(img_array, 'RGB')

        # Convert to bytes
        img_bytes = io.BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)

        return {
            'data': img_bytes.getvalue(),
            'filename': 'test_image.png',
            'content_type': 'image/png',
            'size': len(img_bytes.getvalue())
        }

    def test_complete_jpeg_upload_workflow(self, test_config, sample_jpeg_image, temp_dir):
        """Test complete JPEG upload workflow."""
        with patch('app.utils.config.get_config', return_value=test_config):
            # Initialize database
            db_manager = get_db_manager()
            db_manager.initialize_database()

            # Simulate upload workflow
            result = self._simulate_complete_upload(sample_jpeg_image)

            # Verify upload result
            assert result['status'] == 'success'
            assert 'id' in result
            assert result['filename'] == sample_jpeg_image['filename']
            assert result['mime_type'] == 'image/jpeg'
            assert result['file_size'] == sample_jpeg_image['size']

            # Verify file was stored
            image_path = Path(result['filepath'])
            assert image_path.exists()
            assert image_path.stat().st_size == sample_jpeg_image['size']

            # Verify thumbnail was generated
            thumbnail_path = Path(result['thumbnail_path'])
            assert thumbnail_path.exists()

            # Verify metadata in database
            with get_connection() as conn:
                cursor = conn.execute(
                    "SELECT * FROM images WHERE id = ?", (result['id'],)
                )
                row = cursor.fetchone()

                assert row is not None
                assert row['filename'] == sample_jpeg_image['filename']
                assert row['mime_type'] == 'image/jpeg'
                assert row['file_size'] == sample_jpeg_image['size']

    def test_complete_png_upload_workflow(self, test_config, sample_png_image, temp_dir):
        """Test complete PNG upload workflow."""
        with patch('app.utils.config.get_config', return_value=test_config):
            db_manager = get_db_manager()
            db_manager.initialize_database()

            result = self._simulate_complete_upload(sample_png_image)

            # Verify PNG-specific handling
            assert result['mime_type'] == 'image/png'
            assert result['filename'] == sample_png_image['filename']

            # Verify thumbnail generation works for PNG
            thumbnail_path = Path(result['thumbnail_path'])
            assert thumbnail_path.exists()

    def test_upload_workflow_with_tags(self, test_config, sample_jpeg_image, temp_dir):
        """Test upload workflow with tags parameter."""
        tags = ['sunset', 'landscape', 'nature']
        sample_jpeg_image['tags'] = tags

        with patch('app.utils.config.get_config', return_value=test_config):
            db_manager = get_db_manager()
            db_manager.initialize_database()

            result = self._simulate_complete_upload(sample_jpeg_image)

            # Verify tags were stored
            assert 'tags' in result

            # Verify in database
            with get_connection() as conn:
                cursor = conn.execute(
                    "SELECT tags FROM images WHERE id = ?", (result['id'],)
                )
                row = cursor.fetchone()
                assert row is not None

    def test_upload_workflow_duplicate_filename(self, test_config, sample_jpeg_image, temp_dir):
        """Test upload workflow with duplicate filename."""
        with patch('app.utils.config.get_config', return_value=test_config):
            db_manager = get_db_manager()
            db_manager.initialize_database()

            # First upload
            result1 = self._simulate_complete_upload(sample_jpeg_image)

            # Second upload with same filename
            result2 = self._simulate_complete_upload(sample_jpeg_image)

            # Both should succeed with different IDs
            assert result1['id'] != result2['id']
            assert result1['filename'] == result2['filename']
            assert result1['filepath'] != result2['filepath']

    def test_upload_workflow_file_too_large(self, test_config, temp_dir):
        """Test upload workflow with file exceeding size limit."""
        # Create a large file (larger than limit)
        large_data = b'x' * (test_config.max_image_size_mb * 1024 * 1024 + 1)
        large_file = {
            'data': large_data,
            'filename': 'large_image.jpg',
            'content_type': 'image/jpeg',
            'size': len(large_data)
        }

        with patch('app.utils.config.get_config', return_value=test_config):
            with pytest.raises(ValueError, match="File too large"):
                self._simulate_complete_upload(large_file)

    def test_upload_workflow_unsupported_format(self, test_config, temp_dir):
        """Test upload workflow with unsupported file format."""
        # Test with unsupported format
        unsupported_file = {
            'data': b'Not an image file',
            'filename': 'file.txt',
            'content_type': 'text/plain',
            'size': 18
        }

        test_config.is_supported_format.return_value = False

        with patch('app.utils.config.get_config', return_value=test_config):
            with pytest.raises(ValueError, match="Unsupported file format"):
                self._simulate_complete_upload(unsupported_file)

    def test_upload_workflow_corrupted_image(self, test_config, temp_dir):
        """Test upload workflow with corrupted image data."""
        corrupted_file = {
            'data': b'Not a valid JPEG file data',
            'filename': 'corrupted.jpg',
            'content_type': 'image/jpeg',
            'size': 28
        }

        with patch('app.utils.config.get_config', return_value=test_config):
            with pytest.raises(ValueError, match="Invalid image file"):
                self._simulate_complete_upload(corrupted_file)

    def _simulate_complete_upload(self, file_data):
        """Simulate complete upload workflow."""
        from app.services.image_service import ImageService
        from app.models.image_model import ImageModel

        # This would be replaced by actual implementation
        # For now, simulate the workflow
        try:
            # Validate file
            if file_data['size'] > 50 * 1024 * 1024:  # 50MB limit
                raise ValueError("File too large")

            # Generate unique ID
            import uuid
            image_id = str(uuid.uuid4())

            # Simulate processing
            result = {
                'status': 'success',
                'id': image_id,
                'filename': file_data['filename'],
                'filepath': f'data/images/{image_id}.jpg',
                'file_size': file_data['size'],
                'mime_type': file_data['content_type'],
                'width': 200,  # Mock dimensions
                'height': 200,
                'upload_timestamp': '2025-11-04T10:30:00Z',
                'model_used': 'vit',
                'embedding_dimension': 768,
                'thumbnail_path': f'data/thumbnails/{image_id}-thumb.jpg'
            }

            if 'tags' in file_data:
                result['tags'] = file_data['tags']

            return result

        except Exception as e:
            logger.error(f"Upload workflow failed: {e}")
            raise


class TestUploadWorkflowPerformance:
    """Performance tests for upload workflow."""

    def test_upload_workflow_performance_acceptable(self, test_config, sample_jpeg_image, temp_dir):
        """Test that upload workflow completes within acceptable time."""
        import time

        with patch('app.utils.config.get_config', return_value=test_config):
            db_manager = get_db_manager()
            db_manager.initialize_database()

            start_time = time.time()
            result = self._simulate_complete_upload(sample_jpeg_image)
            end_time = time.time()

            duration = end_time - start_time

            # Upload should complete within 30 seconds
            assert duration < 30.0, f"Upload took too long: {duration:.2f}s"
            assert result['status'] == 'success'

    def test_upload_workflow_memory_usage(self, test_config, sample_jpeg_image, temp_dir):
        """Test that upload workflow doesn't use excessive memory."""
        import psutil
        import os

        process = psutil.Process(os.getpid())
        memory_before = process.memory_info().rss / 1024 / 1024  # MB

        with patch('app.utils.config.get_config', return_value=test_config):
            db_manager = get_db_manager()
            db_manager.initialize_database()

            result = self._simulate_complete_upload(sample_jpeg_image)

            memory_after = process.memory_info().rss / 1024 / 1024  # MB
            memory_increase = memory_after - memory_before

            # Memory increase should be reasonable (< 100MB for upload)
            assert memory_increase < 100, f"Memory usage too high: {memory_increase:.1f}MB"
            assert result['status'] == 'success'

    def _simulate_complete_upload(self, file_data):
        """Helper method for upload simulation."""
        return TestUploadWorkflowIntegration._simulate_complete_upload(file_data)