"""
Integration tests for comparison workflow.

Tests verify the complete end-to-end comparison workflow:
1. User performs similarity search
2. User selects results to compare
3. User views side-by-side comparison
4. User can navigate between different result sets
"""

import pytest
import tempfile
import os
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import numpy as np
from PIL import Image


class TestComparisonWorkflowIntegration:
    """Integration tests for the complete comparison workflow"""

    @pytest.fixture
    def setup_comparison_test_data(self):
        """Create test data for comparison workflow"""
        # Create temporary directories
        temp_dir = tempfile.mkdtemp()
        images_dir = Path(temp_dir) / "images"
        thumbnails_dir = Path(temp_dir) / "thumbnails"
        images_dir.mkdir(exist_ok=True)
        thumbnails_dir.mkdir(exist_ok=True)

        # Create test images
        query_img = Image.new('RGB', (1920, 1080), color=(255, 0, 0))  # Red
        result_img1 = Image.new('RGB', (1920, 1080), color=(255, 100, 100))  # Light red
        result_img2 = Image.new('RGB', (1920, 1080), color=(255, 50, 50))   # Medium red

        query_path = images_dir / "query_image.jpg"
        result1_path = images_dir / "result_image_1.jpg"
        result2_path = images_dir / "result_image_2.jpg"

        query_img.save(query_path)
        result_img1.save(result1_path)
        result_img2.save(result2_path)

        # Create thumbnails
        thumb_query = query_img.copy()
        thumb_result1 = result_img1.copy()
        thumb_result2 = result_img2.copy()

        thumb_query_path = thumbnails_dir / "query_image_thumb.jpg"
        thumb_result1_path = thumbnails_dir / "result_image_1_thumb.jpg"
        thumb_result2_path = thumbnails_dir / "result_image_2_thumb.jpg"

        thumb_query.save(thumb_query_path)
        thumb_result1.save(thumb_result1_path)
        thumb_result2.save(thumb_result2_path)

        yield {
            "temp_dir": temp_dir,
            "images_dir": images_dir,
            "thumbnails_dir": thumbnails_dir,
            "query_image": {
                "id": "query-uuid",
                "path": str(query_path),
                "thumb_path": str(thumb_query_path),
                "filename": "query_image.jpg"
            },
            "result_images": [
                {
                    "id": "result-uuid-1",
                    "path": str(result1_path),
                    "thumb_path": str(thumb_result1_path),
                    "filename": "result_image_1.jpg",
                    "similarity_score": 0.95,
                    "rank": 1
                },
                {
                    "id": "result-uuid-2",
                    "path": str(result2_path),
                    "thumb_path": str(thumb_result2_path),
                    "filename": "result_image_2.jpg",
                    "similarity_score": 0.87,
                    "rank": 2
                }
            ]
        }

        # Cleanup
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def mock_image_repo(self):
        """Mock the ImageRepository for comparison operations"""
        mock_repo = Mock()
        mock_repo.find_by_id.side_effect = self._find_by_id_mock
        return mock_repo

    def _find_by_id_mock(self, image_id):
        """Mock function for find_by_id"""
        if image_id == "query-uuid":
            return Mock(
                id="query-uuid",
                filename="query_image.jpg",
                filepath="/images/query_image.jpg",
                width=1920,
                height=1080
            )
        elif image_id.startswith("result-uuid-"):
            return Mock(
                id=image_id,
                filename=f"{image_id}.jpg",
                filepath=f"/images/{image_id}.jpg",
                width=1920,
                height=1080
            )
        return None

    @pytest.fixture
    def mock_similarity_service(self):
        """Mock the similarity service for getting comparison results"""
        mock_service = Mock()
        # In comparison_service.py, _get_similarity_scores is a module level function
        # and SimilarityService is just a wrapper class.
        return mock_service

    def test_complete_comparison_workflow_with_two_results(self, setup_comparison_test_data, mock_image_repo, mock_similarity_service):
        """
        Test complete comparison workflow with two result images
        """
        query_image_id = "query-uuid"
        result_ids = ["result-uuid-1", "result-uuid-2"]

        with patch('app.services.comparison_service._get_image_repository', return_value=mock_image_repo), \
             patch('app.services.comparison_service._get_similarity_service', return_value=mock_similarity_service):

            from app.services.comparison_service import ComparisonService
            service = ComparisonService()

            # Execute comparison workflow
            comparison_data = service.get_comparison_data(
                query_image_id=query_image_id,
                result_ids=result_ids
            )

            # Verify comparison data structure
            assert "query_image" in comparison_data
            assert "result_images" in comparison_data
            assert "comparison_timestamp" in comparison_data

            # Verify query image data
            query_image = comparison_data["query_image"]
            assert query_image["id"] == query_image_id
            assert query_image["filename"] == "query_image.jpg"
            assert query_image["width"] == 1920
            assert query_image["height"] == 1080

            # Verify result images
            result_images = comparison_data["result_images"]
            assert len(result_images) == 2

            # Verify first result
            result1 = result_images[0]
            assert result1["id"] == "result-uuid-1"
            assert result1["similarity_score"] == 1.0
            assert result1["rank"] == 1
            assert result1["filename"] == "result-uuid-1.jpg"

    def test_comparison_workflow_with_single_result(self, setup_comparison_test_data, mock_image_repo, mock_similarity_service):
        """
        Test comparison workflow with single result image
        """
        query_image_id = "query-uuid"
        result_ids = ["result-uuid-1"]

        with patch('app.services.comparison_service._get_image_repository', return_value=mock_image_repo), \
             patch('app.services.comparison_service._get_similarity_service', return_value=mock_similarity_service):

            from app.services.comparison_service import ComparisonService
            service = ComparisonService()

            comparison_data = service.get_comparison_data(
                query_image_id=query_image_id,
                result_ids=result_ids
            )

            # Verify single result handling
            result_images = comparison_data["result_images"]
            assert len(result_images) == 1
            assert result_images[0]["id"] == "result-uuid-1"

    def test_comparison_workflow_error_handling_missing_query_image(self, setup_comparison_test_data, mock_similarity_service):
        """
        Test error handling when query image is missing
        """
        query_image_id = "nonexistent-query-uuid"
        result_ids = ["result-uuid-1", "result-uuid-2"]

        mock_repo = Mock()
        mock_repo.find_by_id.return_value = None

        with patch('app.services.comparison_service._get_image_repository', return_value=mock_repo), \
             patch('app.services.comparison_service._get_similarity_service', return_value=mock_similarity_service):

            from app.services.comparison_service import ComparisonService
            service = ComparisonService()

            # Should raise ImageRetrievalError (due to handle_exceptions wrapper converting it)
            from utils.logging import ImageRetrievalError
            with pytest.raises(ImageRetrievalError, match="Query image not found"):
                service.get_comparison_data(
                    query_image_id=query_image_id,
                    result_ids=result_ids
                )

    def test_comparison_workflow_error_handling_missing_result_images(self, setup_comparison_test_data, mock_similarity_service):
        """
        Test error handling when result images are missing
        """
        query_image_id = "query-uuid"
        result_ids = ["result-uuid-1", "nonexistent-result-uuid"]

        mock_repo = Mock()
        # Mock database to return query image but not the nonexistent result
        def find_by_id_side_effect(image_id):
            if image_id == "query-uuid" or image_id == "result-uuid-1":
                return Mock(
                    id=image_id,
                    filename=f"{image_id}.jpg",
                    filepath=f"/images/{image_id}.jpg",
                    width=1920,
                    height=1080
                )
            return None
        mock_repo.find_by_id.side_effect = find_by_id_side_effect

        with patch('app.services.comparison_service._get_image_repository', return_value=mock_repo), \
             patch('app.services.comparison_service._get_similarity_service', return_value=mock_similarity_service):

            from app.services.comparison_service import ComparisonService
            service = ComparisonService()

            # Should raise ImageRetrievalError
            from utils.logging import ImageRetrievalError
            with pytest.raises(ImageRetrievalError, match="Result image not found"):
                service.get_comparison_data(
                    query_image_id=query_image_id,
                    result_ids=result_ids
                )

    def test_comparison_workflow_error_handling_too_many_results(self, setup_comparison_test_data, mock_image_repo, mock_similarity_service):
        """
        Test error handling when too many results are requested
        """
        query_image_id = "query-uuid"
        result_ids = [f"result-uuid-{i}" for i in range(15)]  # 15 results (exceeds limit)

        with patch('app.services.comparison_service._get_image_repository', return_value=mock_image_repo), \
             patch('app.services.comparison_service._get_similarity_service', return_value=mock_similarity_service):

            from app.services.comparison_service import ComparisonService
            service = ComparisonService()

            # Should raise ImageRetrievalError due to ValidationError inside
            from utils.logging import ImageRetrievalError
            with pytest.raises(ImageRetrievalError, match="Too many result images requested"):
                service.get_comparison_data(
                    query_image_id=query_image_id,
                    result_ids=result_ids
                )