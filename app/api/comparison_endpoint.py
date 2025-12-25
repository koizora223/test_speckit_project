"""
Comparison API endpoint for Image Library Management and Retrieval.

This module provides RESTful API endpoints for image comparison operations
with side-by-side display, result navigation, and error handling.
"""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
import uuid

from app.services.comparison_service import ComparisonService, get_comparison_data
from app.utils.config import get_config
from app.utils.logging import get_logger, handle_exceptions, log_performance, ValidationError, ImageRetrievalError

logger = get_logger(__name__)

# Global service instance
comparison_service: Optional[ComparisonService] = None


def _get_comparison_service() -> ComparisonService:
    """Get or create ComparisonService singleton."""
    global comparison_service
    if comparison_service is None:
        comparison_service = ComparisonService()
    return comparison_service


class ComparisonEndpoint:
    """API endpoint handler for image comparison operations."""

    def __init__(self):
        """Initialize comparison endpoint."""
        self.config = get_config()
        self.comparison_service = _get_comparison_service()

    @handle_exceptions(logger)
    @log_performance("get_comparison")
    def get_comparison(self, query_image_id: str, results_param: str) -> Dict[str, Any]:
        """
        Handle comparison request.

        Path: GET /api/comparison/{query_image_id}?results={result_id_1,result_id_2,...}

        Query Parameters:
        - results: Comma-separated list of result image IDs (max 10)

        Returns:
            Dictionary with comparison data

        Raises:
            ValidationError: If parameters are invalid
            FileNotFoundError: If images don't exist
        """
        # Generate request ID for tracking
        request_id = str(uuid.uuid4())
        logger.info(f"Comparison request: {request_id}")

        try:
            # Parse and validate parameters
            query_image_id = self._validate_query_image_id(query_image_id)
            result_ids = self._parse_result_ids(results_param)

            logger.info(
                f"Executing comparison: query={query_image_id}, "
                f"results={len(result_ids)}, request={request_id}"
            )

            # Execute comparison
            comparison_data = self.comparison_service.get_comparison_data(
                query_image_id=query_image_id,
                result_ids=result_ids
            )

            logger.info(
                f"Comparison completed: {request_id}, "
                f"results={len(comparison_data.get('result_images', []))}"
            )

            return comparison_data

        except ValidationError as e:
            logger.warning(f"Comparison validation failed: {e}")
            return self._create_error_response(
                400,
                "INVALID_PARAMETERS",
                str(e),
                e.details,
                request_id=request_id
            )

        except FileNotFoundError as e:
            logger.warning(f"Image not found for comparison: {e}")
            return self._create_error_response(
                404,
                "IMAGE_NOT_FOUND",
                str(e),
                {"query_image_id": query_image_id} if 'query_image_id' in locals() else {},
                request_id=request_id
            )

        except Exception as e:
            logger.error(f"Comparison error: {e}")
            return self._create_error_response(
                500,
                "COMPARISON_FAILED",
                "Comparison operation failed",
                {"error": str(e)},
                request_id=request_id
            )

    @handle_exceptions(logger)
    @log_performance("batch_get_comparisons")
    def batch_get_comparisons(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle batch comparison request.

        Request Body:
        {
            "comparisons": [
                {"query_image_id": "uuid-1", "result_ids": ["uuid-2", "uuid-3"]},
                {"query_image_id": "uuid-4", "result_ids": ["uuid-5"]}
            ]
        }

        Returns:
            Dictionary with batch comparison results
        """
        request_id = str(uuid.uuid4())
        logger.info(f"Batch comparison request: {request_id}")

        try:
            # Validate request
            comparisons = self._validate_batch_comparison_request(request_data)

            # Execute batch comparison
            results = self.comparison_service.batch_get_comparison_data(comparisons)

            # Format response
            response = {
                'request_id': request_id,
                'batch_size': len(comparisons),
                'comparison_timestamp': datetime.utcnow().isoformat() + 'Z',
                'results': results
            }

            logger.info(f"Batch comparison completed: {request_id}, queries={len(comparisons)}")

            return response

        except ValidationError as e:
            logger.warning(f"Batch comparison validation failed: {e}")
            return self._create_error_response(
                400,
                "INVALID_PARAMETERS",
                str(e),
                e.details,
                request_id=request_id
            )

        except Exception as e:
            logger.error(f"Batch comparison error: {e}")
            return self._create_error_response(
                500,
                "BATCH_COMPARISON_FAILED",
                "Batch comparison operation failed",
                {"error": str(e)},
                request_id=request_id
            )

    @handle_exceptions(logger)
    def get_comparison_statistics(self) -> Dict[str, Any]:
        """
        Get comparison operation statistics.

        Returns:
            Dictionary with comparison statistics
        """
        try:
            stats = self.comparison_service.get_statistics()
            return stats
        except Exception as e:
            logger.error(f"Get comparison statistics error: {e}")
            return self._create_error_response(
                500,
                "STATISTICS_ERROR",
                "Failed to retrieve comparison statistics",
                {"error": str(e)}
            )

    def _validate_query_image_id(self, query_image_id: str) -> str:
        """
        Validate query image ID parameter.

        Args:
            query_image_id: Query image ID from URL path

        Returns:
            Validated query image ID

        Raises:
            ValidationError: If validation fails
        """
        if not query_image_id or not query_image_id.strip():
            raise ValidationError("Query image ID is required", "query_image_id")

        # Basic UUID format validation (optional)
        query_image_id = query_image_id.strip()
        return query_image_id

    def _parse_result_ids(self, results_param: str) -> List[str]:
        """
        Parse result IDs from query parameter.

        Args:
            results_param: Comma-separated result IDs string

        Returns:
            List of result IDs

        Raises:
            ValidationError: If validation fails
        """
        if not results_param:
            raise ValidationError("results parameter is required", "results")

        # Parse comma-separated result IDs
        result_ids = [rid.strip() for rid in results_param.split(',') if rid.strip()]

        if not result_ids:
            raise ValidationError("No valid result IDs provided", "results")

        # Check maximum number of results
        if len(result_ids) > 10:
            raise ValidationError(
                "Too many result images requested (max 10)",
                "results",
                f"{len(result_ids)} results"
            )

        return result_ids

    def _validate_batch_comparison_request(self, request_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Validate batch comparison request parameters.

        Args:
            request_data: Request body data

        Returns:
            List of validated comparison requests

        Raises:
            ValidationError: If validation fails
        """
        if not request_data:
            raise ValidationError("Request body is required", "request_data")

        comparisons = request_data.get('comparisons')
        if not comparisons:
            raise ValidationError("comparisons list is required", "comparisons")

        if not isinstance(comparisons, list):
            raise ValidationError("comparisons must be a list", "comparisons")

        if len(comparisons) < 1:
            raise ValidationError("At least one comparison is required", "comparisons")

        if len(comparisons) > 50:  # Max batch size
            raise ValidationError(
                "Too many comparisons (max 50)",
                "comparisons",
                len(comparisons)
            )

        # Validate each comparison request
        validated_comparisons = []
        for i, comparison in enumerate(comparisons):
            if not isinstance(comparison, dict):
                raise ValidationError(
                    f"Comparison {i} must be an object",
                    f"comparisons[{i}]"
                )

            query_image_id = comparison.get('query_image_id')
            if not query_image_id:
                raise ValidationError(
                    f"query_image_id is required for comparison {i}",
                    f"comparisons[{i}].query_image_id"
                )

            result_ids = comparison.get('result_ids')
            if not result_ids:
                raise ValidationError(
                    f"result_ids is required for comparison {i}",
                    f"comparisons[{i}].result_ids"
                )

            if not isinstance(result_ids, list):
                raise ValidationError(
                    f"result_ids must be a list for comparison {i}",
                    f"comparisons[{i}].result_ids"
                )

            if len(result_ids) > 10:
                raise ValidationError(
                    f"Too many result IDs for comparison {i} (max 10)",
                    f"comparisons[{i}].result_ids",
                    len(result_ids)
                )

            validated_comparisons.append({
                'query_image_id': query_image_id,
                'result_ids': result_ids
            })

        return validated_comparisons

    def _create_error_response(self, status_code: int, error_code: str,
                              message: str, details: Dict[str, Any] = None,
                              request_id: str = None) -> Dict[str, Any]:
        """
        Create standardized error response.

        Args:
            status_code: HTTP status code
            error_code: Application-specific error code
            message: Human-readable error message
            details: Additional error details
            request_id: Request ID for tracking

        Returns:
            Error response dictionary
        """
        response = {
            'error': {
                'code': error_code,
                'message': message,
                'timestamp': datetime.utcnow().isoformat() + 'Z'
            }
        }

        if details:
            response['error']['details'] = details

        if request_id:
            response['error']['request_id'] = request_id

        return response


# Global endpoint instance
comparison_endpoint = ComparisonEndpoint()
