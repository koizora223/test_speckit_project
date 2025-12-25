"""
Integration tests for similarity search workflow.

Tests verify the complete end-to-end workflow:
1. User uploads images
2. Images are processed and embeddings are generated
3. User performs similarity search
4. Similar images are returned with correct ranking
"""
import pytest
import tempfile
import os
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import numpy as np
from PIL import Image


class TestSearchWorkflowIntegration:
    """Integration tests for the complete search workflow"""

    @pytest.fixture
    def setup_test_library(self):
        """Create a test image library with sample images"""
        # Create temporary directories
        temp_dir = tempfile.mkdtemp()
        images_dir = Path(temp_dir) / "images"
        thumbnails_dir = Path(temp_dir) / "thumbnails"
        images_dir.mkdir(exist_ok=True)
        thumbnails_dir.mkdir(exist_ok=True)

        # Create sample test images
        test_images = []
        for i in range(5):
            img = Image.new('RGB', (224, 224), color=(i * 50, i * 50, i * 50))
            img_path = images_dir / f"test_image_{i}.jpg"
            img.save(img_path)
            test_images.append(img_path)

        yield {
            "temp_dir": temp_dir,
            "images_dir": images_dir,
            "thumbnails_dir": thumbnails_dir,
            "test_images": test_images
        }

        # Cleanup
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def mock_image_repo(self):
        """Mock the ImageRepository"""
        mock_repo = Mock()
        
        # Mock find_all_paginated
        mock_repo.find_all_paginated.return_value = {
            "images": [
                {
                    "id": f"image-uuid-{i}",
                    "filename": f"test_image_{i}.jpg",
                    "filepath": f"/images/image-uuid-{i}.jpg",
                    "embedding_vector": np.random.rand(768).astype(np.float32).tobytes(),
                    "model_used": "vit",
                    "thumbnail_path": f"/thumbnails/test_image_{i}.jpg"
                }
                for i in range(5)
            ],
            "pagination": {"total": 5, "page": 1, "limit": 20, "total_pages": 1}
        }
        
        # Mock find_by_id
        def find_by_id_side_effect(image_id):
            return Mock(
                id=image_id,
                filename="test_image_0.jpg",
                filepath="/images/test_image_0.jpg",
                thumbnail_path="/thumbnails/test_image_0.jpg"
            )
        mock_repo.find_by_id.side_effect = find_by_id_side_effect
        
        return mock_repo

    @pytest.fixture
    def mock_search_repo(self):
        """Mock the SearchRepository"""
        mock_repo = Mock()
        mock_repo.save_search_query.return_value = Mock(id="query-uuid-123")
        mock_repo.save_search_results.return_value = []
        return mock_repo

    @pytest.fixture
    def mock_model_manager(self):
        """Mock the model manager for embedding generation"""
        mock_manager = Mock()
        mock_manager.generate_embedding.return_value = np.random.rand(1, 768).astype(np.float32)
        mock_manager.is_model_loaded.return_value = True
        mock_manager.load_model.return_value = True
        mock_manager.switch_model.return_value = True
        return mock_manager

    def test_complete_search_workflow_with_vit_model(self, setup_test_library, mock_image_repo, mock_search_repo, mock_model_manager):
        """
        Test the complete search workflow from query image to results using ViT model
        """
        # Setup
        query_image_id = "image-uuid-0"
        threshold = 0.7
        max_results = 10

        # Mock the similarity service
        with patch('app.services.similarity_service._get_image_repository', return_value=mock_image_repo), \
             patch('app.services.similarity_service._get_search_repository', return_value=mock_search_repo), \
             patch('app.services.similarity_service._get_model_manager', return_value=mock_model_manager), \
             patch('app.services.similarity_service.compute_similarity') as mock_compute:

            # Setup similarity computation mock
            mock_compute.return_value = np.array([0.9, 0.8, 0.7, 0.6])

            from app.services.similarity_service import SimilarityService
            service = SimilarityService()

            # Execute search
            results = service.search(
                query_image_id=query_image_id,
                model="vit",
                similarity_threshold=threshold,
                max_results=max_results
            )

            # Verify results structure
            assert "query_id" in results
            assert "results" in results
            assert len(results["results"]) > 0

            # Verify all results meet threshold
            for result in results["results"]:
                assert result["similarity_score"] >= threshold

    def test_search_with_resnet_model(self, setup_test_library, mock_image_repo, mock_search_repo, mock_model_manager):
        """
        Test search workflow using ResNet model
        """
        query_image_id = "image-uuid-0"

        with patch('app.services.similarity_service._get_image_repository', return_value=mock_image_repo), \
             patch('app.services.similarity_service._get_search_repository', return_value=mock_search_repo), \
             patch('app.services.similarity_service._get_model_manager', return_value=mock_model_manager), \
             patch('app.services.similarity_service.compute_similarity') as mock_compute:

            mock_compute.return_value = np.array([0.85, 0.82])

            from app.services.similarity_service import SimilarityService
            service = SimilarityService()

            results = service.search(
                query_image_id=query_image_id,
                model="resnet",
                similarity_threshold=0.7,
                max_results=10
            )

            assert results["model_used"] == "resnet"
            assert len(results["results"]) >= 2

    def test_search_with_threshold_filtering(self, setup_test_library, mock_image_repo, mock_search_repo, mock_model_manager):
        """
        Test that similarity threshold correctly filters results
        """
        query_image_id = "image-uuid-0"

        with patch('app.services.similarity_service._get_image_repository', return_value=mock_image_repo), \
             patch('app.services.similarity_service._get_search_repository', return_value=mock_search_repo), \
             patch('app.services.similarity_service._get_model_manager', return_value=mock_model_manager), \
             patch('app.services.similarity_service.compute_similarity') as mock_compute:

            # Mock returns various similarity scores
            mock_compute.return_value = np.array([0.95, 0.75, 0.65, 0.55])

            from app.services.similarity_service import SimilarityService
            service = SimilarityService()

            results = service.search(
                query_image_id=query_image_id,
                model="vit",
                similarity_threshold=0.7,
                max_results=10
            )

            # Should only return 2 results (above threshold)
            assert len(results["results"]) == 2
            assert all(r["similarity_score"] >= 0.7 for r in results["results"])

    def test_search_handles_empty_library(self, setup_test_library, mock_image_repo, mock_search_repo, mock_model_manager):
        """
        Test search when library has no images
        """
        query_image_id = "image-uuid-0"

        # Mock empty library
        mock_image_repo.find_all_paginated.return_value = {
            "images": [],
            "pagination": {"total": 0, "page": 1, "limit": 20, "total_pages": 0}
        }

        with patch('app.services.similarity_service._get_image_repository', return_value=mock_image_repo), \
             patch('app.services.similarity_service._get_search_repository', return_value=mock_search_repo), \
             patch('app.services.similarity_service._get_model_manager', return_value=mock_model_manager):

            from app.services.similarity_service import SimilarityService
            service = SimilarityService()

            results = service.search(
                query_image_id=query_image_id,
                model="vit",
                similarity_threshold=0.7,
                max_results=10
            )

            assert len(results["results"]) == 0

    def test_search_result_ranking(self, setup_test_library, mock_image_repo, mock_search_repo, mock_model_manager):
        """
        Test that results are correctly ranked by similarity score
        """
        query_image_id = "image-uuid-0"

        with patch('app.services.similarity_service._get_image_repository', return_value=mock_image_repo), \
             patch('app.services.similarity_service._get_search_repository', return_value=mock_search_repo), \
             patch('app.services.similarity_service._get_model_manager', return_value=mock_model_manager), \
             patch('app.services.similarity_service.compute_similarity') as mock_compute:

            # Mock unsorted results
            mock_compute.return_value = np.array([0.75, 0.90, 0.65, 0.85])

            from app.services.similarity_service import SimilarityService
            service = SimilarityService()

            results = service.search(
                query_image_id=query_image_id,
                model="vit",
                similarity_threshold=0.0,
                max_results=10
            )

            # Verify ranking (descending similarity)
            similarities = [r["similarity_score"] for r in results["results"]]
            assert similarities == sorted(similarities, reverse=True)
            assert similarities[0] == 0.90
            assert similarities[1] == 0.85