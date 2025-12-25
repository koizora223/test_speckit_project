"""
Search API endpoint for Image Library Management and Retrieval.

This module provides RESTful API endpoints for similarity search operations
with model switching, threshold controls, and performance optimization.
"""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
import uuid

from app.services.similarity_service import SimilarityService, search
from app.utils.config import get_config
from app.utils.logging import get_logger, handle_exceptions, log_performance, ValidationError, ImageRetrievalError

logger = get_logger(__name__)

# Global service instance
search_service: Optional[SimilarityService] = None


def _get_search_service() -> SimilarityService:
    """Get or create SimilarityService singleton."""
    global search_service
    if search_service is None:
        search_service = SimilarityService()
    return search_service


class SearchEndpoint:
    """API endpoint handler for similarity search operations."""

    def __init__(self):
        """Initialize search endpoint."""
        self.config = get_config()
        self.search_service = _get_search_service()

    @handle_exceptions(logger)
    @log_performance("similarity_search")
    def search_similar(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle similarity search request.

        Expected request body:
        {
            "query_image_id": "uuid-string",
            "model": "vit",  // optional
            "similarity_threshold": 0.7,  // optional
            "max_results": 10  // optional
        }

        Returns:
            Dictionary with search results
        """
        # Generate request ID for tracking
        request_id = str(uuid.uuid4())
        logger.info(f"Search request: {request_id}")

        try:
            # Validate and extract parameters
            query_image_id, model, threshold, max_results = self._validate_search_request(request_data)

            # Execute search
            logger.info(
                f"Executing search: query={query_image_id}, model={model}, "
                f"threshold={threshold}, max_results={max_results}"
            )

            results = self.search_service.search(
                query_image_id=query_image_id,
                model=model,
                similarity_threshold=threshold,
                max_results=max_results
            )

            # Format response according to API contract
            response = {
                'query_id': results.get('query_id'),
                'model_used': results.get('model_used'),
                'similarity_threshold': results.get('similarity_threshold'),
                'max_results': results.get('max_results'),
                'execution_time_ms': results.get('execution_time_ms'),
                'search_timestamp': results.get('search_timestamp'),
                'results': results.get('results', [])
            }

            logger.info(
                f"Search completed: {request_id}, results={len(response['results'])}, "
                f"time={results.get('execution_time_ms', 0):.1f}ms"
            )

            return response

        except ValidationError as e:
            logger.warning(f"Search validation failed: {e}")
            return self._create_error_response(
                400,
                "INVALID_PARAMETERS",
                str(e),
                e.details,
                request_id=request_id
            )

        except FileNotFoundError as e:
            logger.warning(f"Query image not found: {e}")
            return self._create_error_response(
                404,
                "QUERY_IMAGE_NOT_FOUND",
                "Query image not found",
                {"query_image_id": request_data.get('query_image_id')},
                request_id=request_id
            )

        except ImageRetrievalError as e:
            logger.error(f"Search operation failed: {e}")
            return self._create_error_response(
                422,
                "SEARCH_FAILED",
                "No embeddings available for model or search computation failed",
                {"error": str(e)},
                request_id=request_id
            )

        except Exception as e:
            logger.error(f"Search error: {e}")
            return self._create_error_response(
                500,
                "SEARCH_COMPUTATION_FAILED",
                "Failed to compute similarity scores",
                {"error": str(e)},
                request_id=request_id
            )

    @handle_exceptions(logger)
    @log_performance("batch_similarity_search")
    def batch_search_similar(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle batch similarity search request.

        Expected request body:
        {
            "query_image_ids": ["uuid-1", "uuid-2"],
            "model": "vit",  // optional
            "similarity_threshold": 0.7,  // optional
            "max_results": 10  // optional
        }

        Returns:
            Dictionary with batch search results
        """
        request_id = str(uuid.uuid4())
        logger.info(f"Batch search request: {request_id}")

        try:
            # Validate request
            query_image_ids = self._validate_batch_search_request(request_data)
            model = request_data.get('model', 'vit')
            threshold = request_data.get('similarity_threshold', 0.7)
            max_results = request_data.get('max_results', 20)

            # Execute batch search
            results = self.search_service.batch_search(
                query_image_ids=query_image_ids,
                model=model,
                similarity_threshold=threshold,
                max_results=max_results
            )

            # Format response
            response = {
                'request_id': request_id,
                'batch_size': len(query_image_ids),
                'model_used': model,
                'similarity_threshold': threshold,
                'max_results': max_results,
                'search_timestamp': datetime.utcnow().isoformat() + 'Z',
                'results': results
            }

            logger.info(f"Batch search completed: {request_id}, queries={len(query_image_ids)}")

            return response

        except ValidationError as e:
            logger.warning(f"Batch search validation failed: {e}")
            return self._create_error_response(
                400,
                "INVALID_PARAMETERS",
                str(e),
                e.details,
                request_id=request_id
            )

        except Exception as e:
            logger.error(f"Batch search error: {e}")
            return self._create_error_response(
                500,
                "BATCH_SEARCH_FAILED",
                "Batch search operation failed",
                {"error": str(e)},
                request_id=request_id
            )

    @handle_exceptions(logger)
    @log_performance("switch_model")
    def switch_model(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle model switching request.

        Expected request body:
        {
            "model": "resnet"  // "vit" or "resnet"
        }

        Returns:
            Dictionary with switch result
        """
        request_id = str(uuid.uuid4())
        logger.info(f"Model switch request: {request_id}")

        try:
            # Validate request
            model = self._validate_model_switch_request(request_data)

            # Execute model switch
            result = self.search_service.switch_model(model)

            response = {
                'active_model': result['active_model'],
                'embedding_dimension': result['embedding_dimension'],
                'switch_timestamp': result['switch_timestamp']
            }

            logger.info(f"Model switch completed: {request_id}, model={result['active_model']}")

            return response

        except ValidationError as e:
            logger.warning(f"Model switch validation failed: {e}")
            return self._create_error_response(
                400,
                "INVALID_MODEL",
                str(e),
                e.details,
                request_id=request_id
            )

        except Exception as e:
            logger.error(f"Model switch error: {e}")
            return self._create_error_response(
                503,
                "MODEL_SWITCH_FAILED",
                "Model loading or switching failed",
                {"error": str(e)},
                request_id=request_id
            )

    @handle_exceptions(logger)
    def get_search_capabilities(self) -> Dict[str, Any]:
        """
        Get search capabilities and model information.

        Returns:
            Dictionary with capabilities information
        """
        try:
            capabilities = self.search_service.get_capabilities()
            return capabilities
        except Exception as e:
            logger.error(f"Get capabilities error: {e}")
            return self._create_error_response(
                500,
                "CAPABILITIES_ERROR",
                "Failed to retrieve search capabilities",
                {"error": str(e)}
            )

    @handle_exceptions(logger)
    @log_performance("get_search_statistics")
    def get_search_statistics(self) -> Dict[str, Any]:
        """
        Get search operation statistics.

        Returns:
            Dictionary with search statistics
        """
        try:
            stats = self.search_service.get_statistics()
            return stats
        except Exception as e:
            logger.error(f"Get statistics error: {e}")
            return self._create_error_response(
                500,
                "STATISTICS_ERROR",
                "Failed to retrieve search statistics",
                {"error": str(e)}
            )

    @handle_exceptions(logger)
    @log_performance("precompute_embeddings")
    def precompute_embeddings(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle embedding precomputation request.

        Expected request body:
        {
            "model": "vit",  // optional
            "batch_size": 32  // optional
        }

        Returns:
            Dictionary with precomputation results
        """
        request_id = str(uuid.uuid4())
        logger.info(f"Embedding precompute request: {request_id}")

        try:
            # Validate request
            model = request_data.get('model', 'vit')
            batch_size = request_data.get('batch_size', 32)

            if model not in ['vit', 'resnet']:
                raise ValidationError(
                    f"Invalid model: {model}. Must be 'vit' or 'resnet'",
                    "model",
                    model
                )

            if batch_size < 1 or batch_size > 100:
                raise ValidationError(
                    "Batch size must be between 1 and 100",
                    "batch_size",
                    batch_size
                )

            # Execute precomputation
            result = self.search_service.precompute_embeddings(
                model=model,
                batch_size=batch_size
            )

            response = {
                'request_id': request_id,
                'precomputation_timestamp': datetime.utcnow().isoformat() + 'Z',
                'model': model,
                'batch_size': batch_size,
                'result': result
            }

            logger.info(
                f"Embedding precompute completed: {request_id}, "
                f"processed={result.get('processed', 0)}"
            )

            return response

        except ValidationError as e:
            logger.warning(f"Precompute validation failed: {e}")
            return self._create_error_response(
                400,
                "INVALID_PARAMETERS",
                str(e),
                e.details,
                request_id=request_id
            )

        except Exception as e:
            logger.error(f"Embedding precompute error: {e}")
            return self._create_error_response(
                500,
                "PRECOMPUTE_FAILED",
                "Embedding precomputation failed",
                {"error": str(e)},
                request_id=request_id
            )

    def _validate_search_request(self, request_data: Dict[str, Any]) -> tuple:
        """
        Validate search request parameters.

        Returns:
            Tuple of (query_image_id, model, threshold, max_results)

        Raises:
            ValidationError: If validation fails
        """
        if not request_data:
            raise ValidationError("Request body is required", "request_data")

        query_image_id = request_data.get('query_image_id')
        if not query_image_id:
            raise ValidationError("query_image_id is required", "query_image_id")

        model = request_data.get('model', 'vit')
        if model not in ['vit', 'resnet']:
            raise ValidationError(
                f"Invalid model: {model}. Must be 'vit' or 'resnet'",
                "model",
                model
            )

        threshold = request_data.get('similarity_threshold', 0.7)
        if not isinstance(threshold, (int, float)) or not 0.0 <= threshold <= 1.0:
            raise ValidationError(
                "similarity_threshold must be between 0.0 and 1.0",
                "similarity_threshold",
                threshold
            )

        max_results = request_data.get('max_results', 20)
        if not isinstance(max_results, int) or not 1 <= max_results <= 100:
            raise ValidationError(
                "max_results must be between 1 and 100",
                "max_results",
                max_results
            )

        return query_image_id, model, threshold, max_results

    def _validate_batch_search_request(self, request_data: Dict[str, Any]) -> List[str]:
        """
        Validate batch search request parameters.

        Returns:
            List of query image IDs

        Raises:
            ValidationError: If validation fails
        """
        if not request_data:
            raise ValidationError("Request body is required", "request_data")

        query_image_ids = request_data.get('query_image_ids')
        if not query_image_ids:
            raise ValidationError("query_image_ids is required", "query_image_ids")

        if not isinstance(query_image_ids, list):
            raise ValidationError("query_image_ids must be a list", "query_image_ids")

        if len(query_image_ids) < 1:
            raise ValidationError("At least one query image ID is required", "query_image_ids")

        if len(query_image_ids) > 50:  # Max batch size
            raise ValidationError("Too many query images (max 50)", "query_image_ids", len(query_image_ids))

        return query_image_ids

    def _validate_model_switch_request(self, request_data: Dict[str, Any]) -> str:
        """
        Validate model switch request parameters.

        Returns:
            Model name

        Raises:
            ValidationError: If validation fails
        """
        if not request_data:
            raise ValidationError("Request body is required", "request_data")

        model = request_data.get('model')
        if not model:
            raise ValidationError("model is required", "model")

        if model not in ['vit', 'resnet']:
            raise ValidationError(
                f"Invalid model: {model}. Must be 'vit' or 'resnet'",
                "model",
                model
            )

        return model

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
search_endpoint = SearchEndpoint()
