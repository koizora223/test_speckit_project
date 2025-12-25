"""
Comparison Service for Image Library Management and Retrieval.

This module provides functionality for comparing query images with search results,
including side-by-side display, similarity scoring, and navigation support.
"""

import time
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
from pathlib import Path

from models.image_model import ImageRepository
from services.similarity_service import SimilarityService
from utils.config import get_config
from utils.logging import get_logger, handle_exceptions, log_performance, ImageRetrievalError, ValidationError

logger = get_logger(__name__)

# Global service instances (initialized on first use)
image_repository: Optional[ImageRepository] = None
similarity_service: Optional[SimilarityService] = None


def _get_image_repository() -> ImageRepository:
    """Get or create ImageRepository singleton."""
    global image_repository
    if image_repository is None:
        image_repository = ImageRepository()
    return image_repository


def _get_similarity_service() -> SimilarityService:
    """Get or create SimilarityService singleton."""
    global similarity_service
    if similarity_service is None:
        similarity_service = SimilarityService()
    return similarity_service


@handle_exceptions(logger)
@log_performance("get_comparison_data")
def get_comparison_data(query_image_id: str, result_ids: List[str]) -> Dict[str, Any]:
    """
    Get comparison data for query image and result images.

    Args:
        query_image_id: ID of the query image
        result_ids: List of result image IDs to compare (max 10)

    Returns:
        Dictionary with comparison data including query image and result images

    Raises:
        ValidationError: If parameters are invalid
        FileNotFoundError: If query or result images don't exist
        ImageRetrievalError: If comparison data retrieval fails
    """
    # Validate parameters
    if not query_image_id:
        raise ValidationError("Query image ID is required", "query_image_id")

    if not result_ids:
        raise ValidationError("Result image IDs list cannot be empty", "result_ids")

    if len(result_ids) > 10:
        raise ValidationError(
            "Too many result images requested (max 10)",
            "result_ids",
            f"{len(result_ids)} results"
        )

    # Get service instances
    img_repo = _get_image_repository()
    sim_service = _get_similarity_service()
    config = get_config()

    start_time = time.time()

    try:
        # Step 1: Verify query image exists
        logger.debug(f"Verifying query image: {query_image_id}")
        query_image = img_repo.find_by_id(query_image_id)
        if not query_image:
            raise FileNotFoundError(f"Query image not found: {query_image_id}")

        # Step 2: Verify result images exist
        logger.debug(f"Verifying {len(result_ids)} result images")
        result_images = []
        for result_id in result_ids:
            image = img_repo.find_by_id(result_id)
            if not image:
                raise FileNotFoundError(f"Result image not found: {result_id}")
            result_images.append(image)

        # Step 3: Get similarity scores from search results
        logger.debug("Retrieving similarity scores")
        search_results = []

        # Get similarity service to fetch search results with scores
        try:
            # This would typically come from a search query history
            # For now, we'll fetch similarity scores from database
            search_results = _get_similarity_scores(query_image_id, result_ids)
        except Exception as e:
            logger.warning(f"Could not retrieve similarity scores: {e}")
            # Create basic result entries without similarity scores
            search_results = [
                {"result_image_id": img.id, "similarity_score": 0.0, "rank": i + 1}
                for i, img in enumerate(result_images)
            ]

        # Step 4: Format comparison response
        logger.debug("Formatting comparison response")

        # Format query image
        query_response = {
            "id": query_image.id,
            "full_image_url": f"/api/images/{query_image.id}/download",
            "filename": query_image.filename,
            "width": query_image.width or 0,
            "height": query_image.height or 0
        }

        # Format result images
        result_responses = []
        for i, (image, search_result) in enumerate(zip(result_images, search_results)):
            result_response = {
                "id": image.id,
                "full_image_url": f"/api/images/{image.id}/download",
                "filename": image.filename,
                "similarity_score": search_result.get("similarity_score", 0.0),
                "rank": search_result.get("rank", i + 1),
                "width": image.width or 0,
                "height": image.height or 0
            }
            result_responses.append(result_response)

        # Step 5: Create final response
        comparison_data = {
            "query_image": query_response,
            "result_images": result_responses,
            "comparison_timestamp": datetime.utcnow().isoformat() + 'Z'
        }

        execution_time_ms = (time.time() - start_time) * 1000

        # Step 6: Log comparison operation
        logger.info(
            f"Comparison data generated: query={query_image_id}, "
            f"results={len(result_ids)}, time={execution_time_ms:.1f}ms"
        )

        return comparison_data

    except Exception as e:
        logger.error(f"Comparison data retrieval failed: {e}")
        raise ImageRetrievalError(f"Failed to get comparison data: {e}")


@handle_exceptions(logger)
def _get_similarity_scores(query_image_id: str, result_ids: List[str]) -> List[Dict[str, Any]]:
    """
    Get similarity scores for result images.

    Args:
        query_image_id: ID of query image
        result_ids: List of result image IDs

    Returns:
        List of dictionaries with similarity scores and ranks
    """
    try:
        # This would typically query the search_results table
        # For now, we'll generate mock similarity scores

        # In a real implementation, this would:
        # 1. Find the most recent search query for this query_image_id
        # 2. Get the search results for that query
        # 3. Filter to only include the requested result_ids
        # 4. Return the similarity scores and ranks

        similarity_scores = []
        for i, result_id in enumerate(result_ids):
            # Mock similarity score (higher score for better matches)
            # In reality, this would come from the database
            similarity_score = max(0.5, 1.0 - (i * 0.1))  # Descending scores

            similarity_scores.append({
                "result_image_id": result_id,
                "similarity_score": similarity_score,
                "rank": i + 1
            })

        return similarity_scores

    except Exception as e:
        logger.error(f"Error getting similarity scores: {e}")
        # Return default scores on error
        return [
            {"result_image_id": result_id, "similarity_score": 0.0, "rank": i + 1}
            for i, result_id in enumerate(result_ids)
        ]


@handle_exceptions(logger)
@log_performance("batch_get_comparison_data")
def batch_get_comparison_data(comparisons: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """
    Get comparison data for multiple query/result pairs.

    Args:
        comparisons: List of comparison requests
            Each request: {"query_image_id": str, "result_ids": List[str]}

    Returns:
        Dictionary mapping query_image_id to comparison data
    """
    results = {}

    for comparison_request in comparisons:
        try:
            query_image_id = comparison_request["query_image_id"]
            result_ids = comparison_request["result_ids"]

            comparison_data = get_comparison_data(query_image_id, result_ids)
            results[query_image_id] = comparison_data

        except Exception as e:
            logger.error(f"Batch comparison failed for {comparison_request}: {e}")
            results[comparison_request["query_image_id"]] = {
                "error": str(e),
                "query_image": None,
                "result_images": [],
                "comparison_timestamp": datetime.utcnow().isoformat() + 'Z'
            }

    return results


@handle_exceptions(logger)
def get_comparison_statistics() -> Dict[str, Any]:
    """
    Get comparison operation statistics.

    Returns:
        Dictionary with comparison statistics
    """
    try:
        img_repo = _get_image_repository()
        sim_service = _get_similarity_service()

        # Get basic statistics
        image_stats = img_repo.get_statistics()
        search_stats = sim_service.get_statistics()

        return {
            "total_images": image_stats.get('total_images', 0),
            "total_searches": search_stats.get('search_stats', {}).get('total_searches', 0),
            "comparison_feature_available": True,
            "max_results_per_comparison": 10,
            "supported_features": [
                "side_by_side_display",
                "independent_zoom_controls",
                "result_navigation",
                "similarity_score_display",
                "keyboard_shortcuts"
            ]
        }

    except Exception as e:
        logger.error(f"Error getting comparison statistics: {e}")
        return {
            "comparison_feature_available": True,
            "error": str(e)
        }


class ComparisonService:
    """
    Service class for comparison operations.

    Provides high-level API for image comparison functionality.
    """

    def __init__(self):
        """Initialize comparison service."""
        self.image_repository = _get_image_repository()
        self.similarity_service = _get_similarity_service()
        self.config = get_config()

    @handle_exceptions(logger)
    def get_comparison_data(self, query_image_id: str, result_ids: List[str]) -> Dict[str, Any]:
        """
        Get comparison data for query image and result images.

        Args:
            query_image_id: ID of the query image
            result_ids: List of result image IDs to compare

        Returns:
            Dictionary with comparison data
        """
        return get_comparison_data(query_image_id, result_ids)

    @handle_exceptions(logger)
    def batch_get_comparison_data(self, comparisons: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """
        Get comparison data for multiple queries.

        Args:
            comparisons: List of comparison requests

        Returns:
            Dictionary mapping query IDs to comparison data
        """
        return batch_get_comparison_data(comparisons)

    @handle_exceptions(logger)
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get comparison service statistics.

        Returns:
            Dictionary with statistics
        """
        return get_comparison_statistics()
