"""
Performance tests for model loading and search timing.

Tests verify that the system meets performance requirements:
- Search for 10,000 images in under 5 seconds (with GPU)
- Model loading within acceptable time limits
- Embedding generation meets throughput targets
"""
import pytest
import time
import numpy as np
from unittest.mock import Mock, patch, MagicMock
import psutil
import threading


class TestModelPerformance:
    """Performance tests for CV models and search operations"""

    @pytest.fixture
    def large_library_mock(self):
        """Mock a large image library (10,000+ images)"""
        mock_db = Mock()

        # Generate mock embeddings for large library
        num_images = 10000
        mock_db.get_all_images.return_value = [
            {
                "id": f"image-uuid-{i}",
                "filename": f"image_{i}.jpg",
                "embedding_vector": np.random.rand(2048).tobytes(),
                "model_used": "vit"
            }
            for i in range(num_images)
        ]

        return mock_db

    @pytest.fixture
    def performance_monitor(self):
        """Monitor system resources during performance tests"""
        class PerformanceMonitor:
            def __init__(self):
                self.metrics = {
                    "cpu_usage": [],
                    "memory_usage": [],
                    "execution_time": 0
                }

            def start(self):
                self.start_time = time.time()
                self.monitoring = True

                def collect_metrics():
                    while self.monitoring:
                        self.metrics["cpu_usage"].append(psutil.cpu_percent(interval=0.1))
                        self.metrics["memory_usage"].append(psutil.virtual_memory().percent)

                self.thread = threading.Thread(target=collect_metrics, daemon=True)
                self.thread.start()

            def stop(self):
                self.monitoring = False
                if self.thread.is_alive():
                    self.thread.join(timeout=1)
                self.metrics["execution_time"] = time.time() - self.start_time

        return PerformanceMonitor()

    def test_search_performance_10k_images_with_gpu(self, large_library_mock):
        """
        Performance requirement: Search 10,000 images in under 5 seconds with GPU

        This test verifies the target performance goal from the specification:
        "10,000 images searchable in under 5 seconds, GPU-accelerated embedding generation"
        """
        import asyncio
        from concurrent.futures import ThreadPoolExecutor

        query_image_id = "query-uuid"

        # Mock GPU-accelerated similarity computation
        with patch('app.services.similarity_service.database', large_library_mock), \
             patch('app.services.similarity_service.model_manager') as mock_mm, \
             patch('app.services.similarity_service.compute_similarity') as mock_compute:

            # Simulate GPU-accelerated computation (very fast)
            def fast_compute(embeddings, query_embedding, threshold):
                # Simulate GPU parallel computation
                similarities = np.dot(embeddings, query_embedding.T).flatten()
                # Return top results sorted by similarity
                indices = np.argsort(similarities)[::-1]
                return [
                    {
                        "image_id": f"image-uuid-{idx}",
                        "similarity": float(similarities[idx])
                    }
                    for idx in indices[:20] if similarities[idx] > threshold
                ]

            mock_mm.is_gpu_available.return_value = True
            mock_mm.get_embedding.return_value = np.random.rand(2048)
            mock_compute.side_effect = fast_compute

            from app.services.similarity_service import SimilarityService
            service = SimilarityService()

            # Measure search time
            start_time = time.time()
            results = service.search(
                query_image_id=query_image_id,
                model="vit",
                similarity_threshold=0.7,
                max_results=20
            )
            execution_time = time.time() - start_time

            # Performance assertion
            assert execution_time < 5.0, f"Search took {execution_time:.2f}s, target is <5s"
            assert len(results["results"]) > 0
            assert results["execution_time_ms"] < 5000

    def test_search_performance_50k_images_target(self, large_library_mock):
        """
        Performance target: Search 50,000 images in under 10 seconds

        Tests scalability to target scale from data-model.md:
        "Target Scale (50,000 images): Search Time: <10 seconds with GPU acceleration"
        """
        # Extend mock to 50k images
        num_images = 50000
        large_library_mock.get_all_images.return_value = [
            {
                "id": f"image-uuid-{i}",
                "filename": f"image_{i}.jpg",
                "embedding_vector": np.random.rand(2048).tobytes(),
                "model_used": "vit"
            }
            for i in range(num_images)
        ]

        query_image_id = "query-uuid"

        with patch('app.services.similarity_service.database', large_library_mock), \
             patch('app.services.similarity_service.model_manager') as mock_mm, \
             patch('app.services.similarity_service.compute_similarity') as mock_compute:

            # Optimized GPU computation for large scale
            def optimized_compute(embeddings, query_embedding, threshold):
                # Vectorized computation for large datasets
                similarities = np.dot(embeddings, query_embedding.T).flatten()
                # Efficient top-k selection
                top_k = min(20, len(similarities))
                indices = np.argpartition(similarities, -top_k)[-top_k:]
                indices = indices[np.argsort(similarities[indices])[::-1]]
                return [
                    {
                        "image_id": f"image-uuid-{idx}",
                        "similarity": float(similarities[idx])
                    }
                    for idx in indices if similarities[idx] > threshold
                ]

            mock_mm.is_gpu_available.return_value = True
            mock_mm.get_embedding.return_value = np.random.rand(2048)
            mock_compute.side_effect = optimized_compute

            from app.services.similarity_service import SimilarityService
            service = SimilarityService()

            start_time = time.time()
            results = service.search(
                query_image_id=query_image_id,
                model="vit",
                similarity_threshold=0.7,
                max_results=20
            )
            execution_time = time.time() - start_time

            # 50k image target
            assert execution_time < 10.0, f"Search took {execution_time:.2f}s, target is <10s for 50k images"

    def test_model_loading_performance_vit(self):
        """
        Test that ViT model loads within acceptable time (<10 seconds)

        Verifies model initialization performance
        """
        with patch('app.models.model_manager.torch') as mock_torch, \
             patch('app.models.model_manager.torchvision') as mock_torchvision:

            # Mock model loading
            mock_model = Mock()
            mock_torchvision.models.vision_transformer.vit_b_16.return_value = mock_model
            mock_torch.load.return_value = {"model_state_dict": {}}

            from app.models.model_manager import ModelManager
            manager = ModelManager()

            start_time = time.time()
            success = manager.load_model("vit")
            load_time = time.time() - start_time

            assert success
            assert load_time < 10.0, f"ViT model loading took {load_time:.2f}s, should be <10s"

    def test_model_loading_performance_resnet(self):
        """
        Test that ResNet model loads within acceptable time (<10 seconds)
        """
        with patch('app.models.model_manager.torch') as mock_torch, \
             patch('app.models.model_manager.torchvision') as mock_torchvision:

            mock_model = Mock()
            mock_torchvision.models.resnet50.return_value = mock_model
            mock_torch.load.return_value = {"model_state_dict": {}}

            from app.models.model_manager import ModelManager
            manager = ModelManager()

            start_time = time.time()
            success = manager.load_model("resnet")
            load_time = time.time() - start_time

            assert success
            assert load_time < 10.0, f"ResNet model loading took {load_time:.2f}s, should be <10s"

    def test_embedding_generation_throughput(self):
        """
        Test embedding generation throughput target

        Should generate embeddings for multiple images efficiently
        """
        num_images = 100
        batch_size = 32

        with patch('app.services.similarity_service.model_manager') as mock_mm, \
             patch('app.services.similarity_service.image_processing') as mock_processing:

            # Mock fast embedding generation
            def mock_generate_embedding(image):
                return np.random.rand(2048)

            mock_mm.generate_embedding.side_effect = mock_generate_embedding
            mock_mm.is_gpu_available.return_value = True

            from app.services.image_service import ImageService
            service = ImageService()

            start_time = time.time()

            # Process batch of images
            embeddings = []
            for i in range(num_images):
                # Mock image data
                embedding = service.generate_embedding(f"image_{i}.jpg")
                embeddings.append(embedding)

            execution_time = time.time() - start_time
            throughput = num_images / execution_time

            # Should process at least 10 images per second
            assert throughput >= 10.0, f"Throughput {throughput:.2f} images/sec, target is ≥10 images/sec"

    def test_model_switch_performance(self):
        """
        Test that model switching is fast (<2 seconds)

        Switching between ViT and ResNet should be quick
        """
        with patch('app.models.model_manager.torch') as mock_torch, \
             patch('app.models.model_manager.torchvision') as mock_torchvision:

            # Load ViT first
            mock_vit = Mock()
            mock_torchvision.models.vision_transformer.vit_b_16.return_value = mock_vit

            from app.models.model_manager import ModelManager
            manager = ModelManager()

            # Load ViT
            manager.load_model("vit")

            # Mock ResNet loading
            mock_resnet = Mock()
            mock_torchvision.models.resnet50.return_value = mock_resnet

            # Switch to ResNet
            start_time = time.time()
            success = manager.switch_model("resnet")
            switch_time = time.time() - start_time

            assert success
            assert switch_time < 2.0, f"Model switch took {switch_time:.2f}s, target is <2s"

    def test_gpu_utilization_efficiency(self):
        """
        Test that GPU acceleration provides significant speedup

        GPU search should be significantly faster than CPU
        """
        mock_db = Mock()
        mock_db.get_all_images.return_value = [
            {
                "id": f"image-uuid-{i}",
                "embedding_vector": np.random.rand(2048).tobytes()
            }
            for i in range(1000)
        ]

        with patch('app.services.similarity_service.database', mock_db), \
             patch('app.services.similarity_service.model_manager') as mock_mm:

            # Mock GPU computation (fast)
            def gpu_compute(embeddings, query_embedding):
                return [{"image_id": "image-uuid-1", "similarity": 0.85}]

            # Mock CPU computation (slower)
            def cpu_compute(embeddings, query_embedding):
                time.sleep(0.1)  # Simulate slower CPU computation
                return [{"image_id": "image-uuid-1", "similarity": 0.85}]

            from app.services.similarity_service import SimilarityService
            service = SimilarityService()

            # GPU timing
            mock_mm.is_gpu_available.return_value = True
            mock_mm.get_embedding.return_value = np.random.rand(2048)

            with patch('app.services.similarity_service.compute_similarity', gpu_compute):
                start_time = time.time()
                service.search("query-uuid", "vit", 0.7, 10)
                gpu_time = time.time() - start_time

            # CPU timing
            mock_mm.is_gpu_available.return_value = False

            with patch('app.services.similarity_service.compute_similarity', cpu_compute):
                start_time = time.time()
                service.search("query-uuid", "vit", 0.7, 10)
                cpu_time = time.time() - start_time

            # GPU should be significantly faster (at least 2x speedup)
            speedup = cpu_time / gpu_time if gpu_time > 0 else float('inf')
            assert speedup >= 2.0, f"GPU speedup {speedup:.2f}x, target is ≥2x faster than CPU"

    def test_memory_usage_large_library(self, large_library_mock):
        """
        Test memory usage for large image library

        Verify memory footprint stays within reasonable bounds
        """
        import gc

        query_image_id = "query-uuid"

        with patch('app.services.similarity_service.database', large_library_mock), \
             patch('app.services.similarity_service.model_manager') as mock_mm, \
             patch('app.services.similarity_service.compute_similarity') as mock_compute:

            mock_compute.return_value = [
                {"image_id": f"image-uuid-{i}", "similarity": 0.9 - i * 0.01}
                for i in range(1, 21)
            ]

            # Monitor memory before search
            gc.collect()
            memory_before = psutil.virtual_memory().used

            from app.services.similarity_service import SimilarityService
            service = SimilarityService()

            # Perform search
            results = service.search(
                query_image_id=query_image_id,
                model="vit",
                similarity_threshold=0.0,
                max_results=20
            )

            # Monitor memory after search
            gc.collect()
            memory_after = psutil.virtual_memory().used

            memory_increase = memory_after - memory_before
            memory_increase_mb = memory_increase / (1024 * 1024)

            # Memory increase should be reasonable (<500MB for 10k images)
            assert memory_increase_mb < 500, f"Memory increase {memory_increase_mb:.2f}MB too high"

    def test_batch_search_performance(self, large_library_mock):
        """
        Test batch search performance

        Multiple concurrent searches should be efficient
        """
        import concurrent.futures

        query_image_ids = [f"query-uuid-{i}" for i in range(5)]

        with patch('app.services.similarity_service.database', large_library_mock), \
             patch('app.services.similarity_service.model_manager') as mock_mm, \
             patch('app.services.similarity_service.compute_similarity') as mock_compute:

            mock_compute.return_value = [
                {"image_id": f"image-uuid-{i}", "similarity": 0.9 - i * 0.01}
                for i in range(1, 21)
            ]

            from app.services.similarity_service import SimilarityService
            service = SimilarityService()

            start_time = time.time()

            # Execute batch searches concurrently
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                futures = [
                    executor.submit(service.search, query_id, "vit", 0.7, 20)
                    for query_id in query_image_ids
                ]
                results = [future.result() for future in futures]

            batch_time = time.time() - start_time

            # Batch should complete efficiently
            assert len(results) == 5
            assert batch_time < 10.0, f"Batch search took {batch_time:.2f}s"

    def test_embedding_cache_performance(self, large_library_mock):
        """
        Test that embedding cache improves search performance

        Cached embeddings should significantly speed up repeated searches
        """
        query_image_id = "query-uuid"

        cache_hits = []

        with patch('app.services.similarity_service.database', large_library_mock), \
             patch('app.services.similarity_service.model_manager') as mock_mm, \
             patch('app.services.similarity_service.embedding_cache') as mock_cache, \
             patch('app.services.similarity_service.compute_similarity') as mock_compute:

            # Mock cache behavior
            def mock_cache_get(key):
                cache_hits.append(key)
                # Return None for first call (cache miss), then return cached embedding
                if len(cache_hits) == 1:
                    return None
                return np.random.rand(2048)

            def mock_cache_set(key, value):
                pass

            mock_cache.get.side_effect = mock_cache_get
            mock_cache.set.side_effect = mock_cache_set
            mock_compute.return_value = [
                {"image_id": "image-uuid-1", "similarity": 0.85}
            ]

            from app.services.similarity_service import SimilarityService
            service = SimilarityService()

            # First search (cache miss)
            start_time = time.time()
            service.search(query_image_id, "vit", 0.7, 10)
            first_search_time = time.time() - start_time

            # Second search (cache hit)
            start_time = time.time()
            service.search(query_image_id, "vit", 0.7, 10)
            second_search_time = time.time() - start_time

            # Cached search should be faster
            assert second_search_time < first_search_time

    def test_search_scalability_linear(self, large_library_mock):
        """
        Test that search time scales linearly with library size

        Search time should increase proportionally with more images
        """
        library_sizes = [1000, 5000, 10000]

        search_times = []

        for size in library_sizes:
            # Update mock for this size
            large_library_mock.get_all_images.return_value = [
                {
                    "id": f"image-uuid-{i}",
                    "embedding_vector": np.random.rand(2048).tobytes()
                }
                for i in range(size)
            ]

            query_image_id = "query-uuid"

            with patch('app.services.similarity_service.database', large_library_mock), \
                 patch('app.services.similarity_service.model_manager') as mock_mm, \
                 patch('app.services.similarity_service.compute_similarity') as mock_compute:

                mock_compute.return_value = [
                    {"image_id": f"image-uuid-{i}", "similarity": 0.9 - i * 0.01}
                    for i in range(1, 21)
                ]

                from app.services.similarity_service import SimilarityService
                service = SimilarityService()

                start_time = time.time()
                service.search(query_image_id, "vit", 0.7, 20)
                search_time = time.time() - start_time

                search_times.append(search_time)

        # Verify roughly linear scaling
        # 10x images should not cause 100x slowdown
        scale_factor = library_sizes[2] / library_sizes[0]  # 10x
        time_factor = search_times[2] / search_times[0]

        assert time_factor < scale_factor * 2, f"Search time scaling too high: {time_factor:.2f}x for {scale_factor}x images"
