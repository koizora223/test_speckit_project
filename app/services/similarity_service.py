"""
Similarity Service for Image Library Management and Retrieval.

This module provides similarity search functionality using computer vision models
to find visually similar images in the library.
"""

import time
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
from pathlib import Path

from models.search_model import SearchQuery, SearchResult, SearchRepository
from models.image_model import ImageRepository, ImageModel
from models.model_manager import ModelManager
from utils.database import get_connection
from utils.config import get_config
from utils.logging import get_logger, handle_exceptions, log_performance, ImageRetrievalError, ValidationError, DatabaseError

logger = get_logger(__name__)

# Global service instances (initialized on first use)
model_manager: Optional[ModelManager] = None
search_repository: Optional[SearchRepository] = None
image_repository: Optional[ImageRepository] = None


def _get_model_manager() -> ModelManager:
    """Get or create ModelManager singleton."""
    global model_manager
    if model_manager is None:
        model_manager = ModelManager()
    return model_manager


def _get_search_repository() -> SearchRepository:
    """Get or create SearchRepository singleton."""
    global search_repository
    if search_repository is None:
        search_repository = SearchRepository()
    return search_repository


def _get_image_repository() -> ImageRepository:
    """Get or create ImageRepository singleton."""
    global image_repository
    if image_repository is None:
        image_repository = ImageRepository()
    return image_repository


def compute_similarity(embeddings: np.ndarray, query_embedding: np.ndarray,
                      threshold: float = 0.7) -> List[Dict[str, Any]]:
    """
    Compute cosine similarity between query embedding and library embeddings.

    Args:
        embeddings: Matrix of library embeddings (N x D)
        query_embedding: Query embedding vector (D,)
        threshold: Minimum similarity score to include in results

    Returns:
        List of dicts with image_id and similarity score, sorted by similarity
    """
    # Ensure arrays are 2D
    if query_embedding.ndim == 1:
        query_embedding = query_embedding.reshape(1, -1)

    # Compute cosine similarity: (A . B) / (||A|| * ||B||)
    # Since embeddings are normalized, this simplifies to dot product
    similarities = np.dot(embeddings, query_embedding.T).flatten()

    return similarities


@handle_exceptions(logger)
@log_performance("similarity_search")
def search(query_image_id: str, model: str = "vit",
           similarity_threshold: float = 0.7,
           max_results: int = 20) -> Dict[str, Any]:
    """
    Perform similarity search for a query image.

    Args:
        query_image_id: ID of the query image
        model: Model to use ('vit' or 'resnet')
        similarity_threshold: Minimum similarity score (0.0-1.0)
        max_results: Maximum number of results to return

    Returns:
        Dictionary with search results and metadata

    Raises:
        ImageRetrievalError: If search fails
        ValidationError: If parameters are invalid
    """
    # Validate parameters
    if similarity_threshold < 0.0 or similarity_threshold > 1.0:
        raise ValidationError(
            "Similarity threshold must be between 0.0 and 1.0",
            "similarity_threshold",
            similarity_threshold
        )

    if max_results < 1 or max_results > 100:
        raise ValidationError(
            "Max results must be between 1 and 100",
            "max_results",
            max_results
        )

    # Get service instances
    model_mgr = _get_model_manager()
    search_repo = _get_search_repository()
    image_repo = _get_image_repository()
    config = get_config()

    start_time = time.time()

    try:
        # Step 1: Load query image
        query_image = image_repo.find_by_id(query_image_id)
        if not query_image:
            raise ImageRetrievalError(f"Query image not found: {query_image_id}")

        # Step 2: Ensure model is loaded
        if not model_mgr.is_model_loaded(model):
            logger.info(f"Loading {model} model for similarity search")
            model_mgr.load_model(model)

        # Step 3: Get query image embedding
        logger.debug(f"Generating embedding for query image: {query_image_id}")
        query_embedding = model_mgr.generate_embedding(
            query_image.filepath or query_image.thumbnail_path,
            model_name=model
        )

        # Step 4: Get all library images (excluding query image) using the SAME model
        logger.debug(f"Retrieving all library images using model {model} for similarity search")
        all_library_images = []
        page = 1
        while True:
            library_result = image_repo.find_all_paginated(
                page=page,
                limit=100,
                sort_field='upload_timestamp',
                order='desc',
                model_used=model
            )
            images = library_result['images']
            if not images:
                break
            all_library_images.extend(images)
            if page >= library_result['pagination']['total_pages']:
                break
            page += 1

        if not all_library_images:
            logger.warning("No images in library for similarity search")
            return {
                'query_id': None,
                'model_used': model,
                'similarity_threshold': similarity_threshold,
                'max_results': max_results,
                'execution_time_ms': 0,
                'search_timestamp': datetime.utcnow().isoformat() + 'Z',
                'results': []
            }

        # Filter out query image from results
        library_images = [img for img in all_library_images if img['id'] != query_image_id]

        if not library_images:
            logger.warning("Only query image in library, no results available")
            return {
                'query_id': None,
                'model_used': model,
                'similarity_threshold': similarity_threshold,
                'max_results': max_results,
                'execution_time_ms': 0,
                'search_timestamp': datetime.utcnow().isoformat() + 'Z',
                'results': []
            }

        # Step 5: Extract embeddings from library images
        logger.debug(f"Extracting embeddings for {len(library_images)} library images")
        library_embeddings = []
        valid_images = []

        for img in library_images:
            if img.get('embedding_vector'):
                try:
                    # Decode embedding from database
                    embedding = np.frombuffer(img['embedding_vector'], dtype=np.float32)
                    library_embeddings.append(embedding)
                    valid_images.append(img)
                except (ValueError, TypeError) as e:
                    logger.warning(f"Failed to decode embedding for image {img['id']}: {e}")
                    continue

        if not library_embeddings:
            raise ImageRetrievalError(
                f"No valid embeddings found in library for similarity search"
            )

        # Convert to numpy array (N x D)
        embeddings_matrix = np.array(library_embeddings)

        # Step 6: Compute similarities
        logger.debug("Computing cosine similarities")
        similarities = compute_similarity(embeddings_matrix, query_embedding, similarity_threshold)
        
        # Clip similarities to [0, 1] range to handle precision issues
        similarities = np.clip(similarities, 0.0, 1.0)

        # Step 7: Create results with metadata
        results = []
        for i, (img, similarity) in enumerate(zip(valid_images, similarities)):
            result = {
                'result_image_id': img['id'],
                'similarity_score': float(similarity),
                'rank': i + 1,
                'thumbnail_url': img.get('thumbnail_path'),
                'filename': img.get('filename')
            }
            results.append(result)

        # Step 8: Sort by similarity (descending) and apply filters
        results.sort(key=lambda x: x['similarity_score'], reverse=True)

        # Apply threshold filter
        results = [r for r in results if r['similarity_score'] >= similarity_threshold]

        # Apply max results limit
        results = results[:max_results]

        # Update ranks after filtering
        for i, result in enumerate(results):
            result['rank'] = i + 1

        # Step 9: Create and save search query
        execution_time_ms = (time.time() - start_time) * 1000

        search_query = SearchQuery(
            query_image_id=query_image_id,
            model=model,
            similarity_threshold=similarity_threshold,
            max_results=max_results,
            execution_time_ms=execution_time_ms
        )

        # Save search query
        saved_query = search_repo.save_search_query(search_query)

        # Step 10: Create and save search results
        search_results = []
        for result in results:
            search_result = SearchResult(
                query_id=saved_query.id,
                result_image_id=result['result_image_id'],
                similarity_score=result['similarity_score'],
                rank=result['rank']
            )
            search_results.append(search_result)

        if search_results:
            search_repo.save_search_results(saved_query.id, search_results)

        # Step 11: Log search operation
        logger.info(
            f"Similarity search completed: query={query_image_id}, "
            f"model={model}, results={len(results)}, "
            f"time={execution_time_ms:.1f}ms"
        )

        # Step 12: Return formatted response
        return {
            'query_id': saved_query.id,
            'model_used': model,
            'similarity_threshold': similarity_threshold,
            'max_results': max_results,
            'execution_time_ms': round(execution_time_ms, 2),
            'search_timestamp': datetime.utcnow().isoformat() + 'Z',
            'results': results
        }

    except Exception as e:
        logger.error(f"Similarity search failed: {e}")
        raise ImageRetrievalError(f"Similarity search failed: {e}")


@handle_exceptions(logger)
@log_performance("batch_similarity_search")
def batch_similarity_search(query_image_ids: List[str],
                           model: str = "vit",
                           similarity_threshold: float = 0.7,
                           max_results: int = 20) -> Dict[str, List[Dict[str, Any]]]:
    """
    Perform similarity search for multiple query images.

    Args:
        query_image_ids: List of query image IDs
        model: Model to use ('vit' or 'resnet')
        similarity_threshold: Minimum similarity score
        max_results: Maximum results per query

    Returns:
        Dictionary mapping query_id to search results
    """
    results = {}

    for query_id in query_image_ids:
        try:
            search_result = search(
                query_image_id=query_id,
                model=model,
                similarity_threshold=similarity_threshold,
                max_results=max_results
            )
            results[query_id] = search_result
        except Exception as e:
            logger.error(f"Batch search failed for {query_id}: {e}")
            results[query_id] = {
                'error': str(e),
                'results': []
            }

    return results


@handle_exceptions(logger)
def get_model_switch_capability() -> Dict[str, Any]:
    """
    Get information about model switching capabilities.

    Returns:
        Dictionary with model switching information
    """
    model_mgr = _get_model_manager()
    loaded_models = model_mgr.get_loaded_models()
    available_models = model_mgr.get_model_list()

    return {
        'available_models': available_models,
        'loaded_models': loaded_models,
        'active_model': model_mgr.get_active_model(),
        'switch_supported': True
    }


@handle_exceptions(logger)
def switch_search_model(model_name: str) -> Dict[str, Any]:
    """
    Switch the active model for similarity search.

    Args:
        model_name: Model to switch to ('vit' or 'resnet')

    Returns:
        Dictionary with switch result

    Raises:
        ValidationError: If model is not supported
        ImageRetrievalError: If switch fails
    """
    if model_name not in ['vit', 'resnet', 'osnet']:
        raise ValidationError(
            f"Unsupported model: {model_name}. Must be 'vit', 'resnet' or 'osnet'",
            "model",
            model_name
        )

    model_mgr = _get_model_manager()

    if not model_mgr.switch_model(model_name):
        raise ImageRetrievalError(f"Failed to switch to model: {model_name}")

    return {
        'active_model': model_mgr.get_active_model(),
        'embedding_dimension': model_mgr.get_embedding_dimension(model_name),
        'switch_timestamp': datetime.utcnow().isoformat() + 'Z'
    }


@handle_exceptions(logger)
@log_performance("precompute_all_embeddings")
def precompute_embeddings(model: str = "vit", batch_size: int = 32) -> Dict[str, int]:
    """
    Precompute embeddings for all images in the library.

    Args:
        model: Model to use for embedding generation
        batch_size: Number of images to process per batch

    Returns:
        Dictionary with processing statistics

    Raises:
        ImageRetrievalError: If precomputation fails
    """
    image_repo = _get_image_repository()
    model_mgr = _get_model_manager()
    config = get_config()
    
    # Ensure we have a valid model name
    if model is None:
        model = model_mgr.get_active_model() or config.default_model or "vit"

    logger.info(f"Starting embedding precomputation for model: {model}")

    try:
        # Step 1: Get all images from the library using pagination
        all_images = []
        page = 1
        while True:
            library_result = image_repo.find_all_paginated(page=page, limit=100)
            images = library_result['images']
            if not images:
                break
            all_images.extend(images)
            if page >= library_result['pagination']['total_pages']:
                break
            page += 1

        if not all_images:
            logger.info("Library is empty, no embeddings to generate")
            return {'processed': 0, 'skipped': 0, 'total': 0}

        # Step 2: Process all images
        images_to_process = all_images

        # Generate embeddings in batches
        processed = 0
        errors = 0

        for i in range(0, len(images_to_process), batch_size):
            batch = images_to_process[i:i + batch_size]
            
            try:
                # Generate embeddings for batch
                embeddings = model_mgr.batch_generate_embeddings(
                    [img['filepath'] for img in batch],
                    model_name=model,
                    batch_size=batch_size
                )

                # Update images with new embeddings
                for img, embedding in zip(batch, embeddings):
                    # Update in database
                    with get_connection() as conn:
                        conn.execute("""
                            UPDATE images
                            SET embedding_vector = ?, model_used = ?, embedding_dimension = ?
                            WHERE id = ?
                        """, (
                            embedding.tobytes(),
                            model,
                            len(embedding),
                            img['id']
                        ))
                        conn.commit()
                    processed += 1

                logger.info(f"Processed batch {i//batch_size + 1}: {len(batch)} images")

            except Exception as e:
                logger.error(f"Batch processing failed: {e}")
                errors += len(batch)

        logger.info(f"Embedding precomputation completed: processed={processed}, errors={errors}")

        return {
            'processed': processed,
            'errors': errors,
            'total_images': len(all_images),
            'model': model
        }

    except Exception as e:
        logger.error(f"Embedding precomputation failed: {e}")
        raise ImageRetrievalError(f"Embedding precomputation failed: {e}")


@handle_exceptions(logger)
def get_search_statistics() -> Dict[str, Any]:
    """
    Get similarity search statistics.

    Returns:
        Dictionary with search statistics
    """
    search_repo = _get_search_repository()
    image_repo = _get_image_repository()
    model_mgr = _get_model_manager()

    # Get search statistics
    search_stats = search_repo.get_search_statistics()

    # Get image statistics
    image_stats = image_repo.get_statistics()

    # Get model information
    device_info = model_mgr.get_device_info()

    return {
        'search_stats': search_stats,
        'image_stats': image_stats,
        'model_info': {
            'active_model': model_mgr.get_active_model(),
            'loaded_models': model_mgr.get_loaded_models(),
            'device_info': device_info
        }
    }


class SimilarityService:
    """
    Service class for similarity search operations.

    Provides high-level API for similarity search functionality.
    """

    def __init__(self):
        """Initialize similarity service."""
        self.model_manager = _get_model_manager()
        self.search_repository = _get_search_repository()
        self.image_repository = _get_image_repository()
        self.config = get_config()

    @handle_exceptions(logger)
    def search(self, query_image_id: str, model: str = "vit",
               similarity_threshold: float = 0.7,
               max_results: int = 20) -> Dict[str, Any]:
        """
        Perform similarity search for a query image.

        Args:
            query_image_id: ID of the query image
            model: Model to use ('vit' or 'resnet')
            similarity_threshold: Minimum similarity score (0.0-1.0)
            max_results: Maximum number of results to return

        Returns:
            Dictionary with search results and metadata
        """
        return search(
            query_image_id=query_image_id,
            model=model,
            similarity_threshold=similarity_threshold,
            max_results=max_results
        )

    @handle_exceptions(logger)
    def batch_search(self, query_image_ids: List[str],
                    model: str = "vit",
                    similarity_threshold: float = 0.7,
                    max_results: int = 20) -> Dict[str, List[Dict[str, Any]]]:
        """
        Perform similarity search for multiple query images.

        Args:
            query_image_ids: List of query image IDs
            model: Model to use
            similarity_threshold: Minimum similarity score
            max_results: Maximum results per query

        Returns:
            Dictionary mapping query_id to search results
        """
        return batch_similarity_search(
            query_image_ids=query_image_ids,
            model=model,
            similarity_threshold=similarity_threshold,
            max_results=max_results
        )

    @handle_exceptions(logger)
    def get_capabilities(self) -> Dict[str, Any]:
        """
        Get service capabilities.

        Returns:
            Dictionary with capability information
        """
        return get_model_switch_capability()

    @handle_exceptions(logger)
    def switch_model(self, model_name: str) -> Dict[str, Any]:
        """
        Switch active model.

        Args:
            model_name: Model to switch to

        Returns:
            Dictionary with switch result
        """
        return switch_search_model(model_name)

    @handle_exceptions(logger)
    def precompute_embeddings(self, model: str = "vit",
                             batch_size: int = 32) -> Dict[str, int]:
        """
        Precompute embeddings for all images.

        Args:
            model: Model to use
            batch_size: Batch size for processing

        Returns:
            Dictionary with processing statistics
        """
        return precompute_embeddings(model=model, batch_size=batch_size)

    @handle_exceptions(logger)
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get service statistics.

        Returns:
            Dictionary with statistics
        """
        return get_search_statistics()
