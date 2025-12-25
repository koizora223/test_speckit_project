"""
Contract tests for similarity search endpoint.

Tests verify that the /api/search/similar endpoint conforms to the API contract
specified in contracts/api.md.
"""
import pytest
import json
from unittest.mock import Mock, patch


class TestSearchEndpointContract:
    """Contract tests for POST /api/search/similar endpoint"""

    @pytest.fixture
    def mock_search_service(self):
        """Mock the search service for testing"""
        mock_service = Mock()
        mock_service.search.return_value = {
            "query_id": "test-query-uuid",
            "model_used": "vit",
            "similarity_threshold": 0.7,
            "max_results": 10,
            "execution_time_ms": 1250,
            "search_timestamp": "2025-11-04T10:35:00Z",
            "results": [
                {
                    "result_image_id": "result-uuid-1",
                    "similarity_score": 0.95,
                    "rank": 1,
                    "thumbnail_url": "/thumbnails/result-uuid-1-thumb.jpg",
                    "filename": "similar-image.jpg"
                }
            ]
        }
        return mock_service

    @pytest.fixture
    def client(self):
        """Create test client for the API"""
        # This would be replaced with actual FastAPI or Streamlit test client
        from app.main import app
        return app.test_client()

    def test_search_endpoint_accepts_valid_request(self, client, mock_search_service):
        """
        Contract: POST /api/search/similar should accept valid JSON request

        Request Body:
        {
            "query_image_id": "uuid-string",
            "model": "vit",
            "similarity_threshold": 0.7,
            "max_results": 10
        }
        """
        request_body = {
            "query_image_id": "test-image-uuid",
            "model": "vit",
            "similarity_threshold": 0.7,
            "max_results": 10
        }

        with patch('app.api.search_endpoint.search_service', mock_search_service):
            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )

            assert response.status_code == 200
            mock_search_service.search.assert_called_once_with(
                query_image_id="test-image-uuid",
                model="vit",
                similarity_threshold=0.7,
                max_results=10
            )

    def test_search_endpoint_returns_valid_response_structure(self, client, mock_search_service):
        """
        Contract: Response should match the specified structure

        Expected Response (200 OK):
        {
            "query_id": "uuid-string",
            "model_used": "vit",
            "similarity_threshold": 0.7,
            "max_results": 10,
            "execution_time_ms": 1250,
            "search_timestamp": "2025-11-04T10:35:00Z",
            "results": [...]
        }
        """
        request_body = {
            "query_image_id": "test-image-uuid",
            "model": "vit"
        }

        with patch('app.api.search_endpoint.search_service', mock_search_service):
            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )

            assert response.status_code == 200
            data = json.loads(response.data)

            # Verify required fields
            assert "query_id" in data
            assert "model_used" in data
            assert "similarity_threshold" in data
            assert "max_results" in data
            assert "execution_time_ms" in data
            assert "search_timestamp" in data
            assert "results" in data
            assert isinstance(data["results"], list)

    def test_search_endpoint_returns_results_with_required_fields(self, client, mock_search_service):
        """
        Contract: Each result should have required fields

        Expected result item:
        {
            "result_image_id": "uuid-string",
            "similarity_score": 0.95,
            "rank": 1,
            "thumbnail_url": "/thumbnails/...jpg",
            "filename": "..."
        }
        """
        request_body = {"query_image_id": "test-image-uuid"}

        with patch('app.api.search_endpoint.search_service', mock_search_service):
            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )

            data = json.loads(response.data)
            assert len(data["results"]) > 0

            result = data["results"][0]
            assert "result_image_id" in result
            assert "similarity_score" in result
            assert "rank" in result
            assert "thumbnail_url" in result
            assert "filename" in result

    def test_search_endpoint_rejects_invalid_query_image_id(self, client):
        """
        Contract: 404 Not Found - Query image not found

        Error Response:
        {
            "error": {
                "code": "ERROR_CODE",
                "message": "Query image not found",
                "timestamp": "2025-11-04T10:55:00Z",
                "request_id": "uuid-string"
            }
        }
        """
        request_body = {"query_image_id": "nonexistent-uuid"}

        with patch('app.api.search_endpoint.search_service') as mock_service:
            mock_service.search.side_effect = FileNotFoundError("Image not found")

            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )

            assert response.status_code == 404
            data = json.loads(response.data)
            assert "error" in data
            assert "message" in data["error"]

    def test_search_endpoint_rejects_invalid_parameters(self, client):
        """
        Contract: 400 Bad Request - Invalid parameters

        Error Response:
        {
            "error": {
                "code": "ERROR_CODE",
                "message": "Invalid similarity_threshold: must be between 0.0 and 1.0",
                "timestamp": "2025-11-04T10:55:00Z",
                "request_id": "uuid-string"
            }
        }
        """
        request_body = {
            "query_image_id": "test-uuid",
            "similarity_threshold": 1.5  # Invalid - must be 0.0-1.0
        }

        response = client.post(
            '/api/search/similar',
            data=json.dumps(request_body),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert "error" in data

    def test_search_endpoint_validates_model_parameter(self, client):
        """
        Contract: Should accept only "vit" or "resnet" for model parameter
        """
        # Valid models
        for model in ["vit", "resnet"]:
            request_body = {
                "query_image_id": "test-uuid",
                "model": model
            }
            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )
            # Should not be 400 for valid model
            if response.status_code == 400:
                data = json.loads(response.data)
                assert "model" not in data["error"]["message"].lower()

    def test_search_endpoint_validates_similarity_threshold_range(self, client):
        """
        Contract: similarity_threshold must be between 0.0 and 1.0
        """
        for threshold in [-0.1, 1.5]:
            request_body = {
                "query_image_id": "test-uuid",
                "similarity_threshold": threshold
            }
            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )
            assert response.status_code == 400

    def test_search_endpoint_validates_max_results_range(self, client):
        """
        Contract: max_results must be between 1 and 100
        """
        for max_results in [0, 101]:
            request_body = {
                "query_image_id": "test-uuid",
                "max_results": max_results
            }
            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )
            assert response.status_code == 400

    def test_search_endpoint_requires_query_image_id(self, client):
        """
        Contract: query_image_id is required
        """
        request_body = {
            "model": "vit"
            # Missing query_image_id
        }

        response = client.post(
            '/api/search/similar',
            data=json.dumps(request_body),
            content_type='application/json'
        )

        assert response.status_code == 400

    def test_search_endpoint_accepts_optional_parameters(self, client, mock_search_service):
        """
        Contract: All parameters except query_image_id are optional
        """
        # Test with only required parameter
        request_body = {"query_image_id": "test-uuid"}

        with patch('app.api.search_endpoint.search_service', mock_search_service):
            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )

            assert response.status_code == 200

    def test_search_endpoint_handles_processing_error(self, client):
        """
        Contract: 500 Internal Server Error - Search computation failed

        Error Response:
        {
            "error": {
                "code": "SEARCH_COMPUTATION_FAILED",
                "message": "Failed to compute similarity scores",
                "timestamp": "2025-11-04T10:55:00Z",
                "request_id": "uuid-string"
            }
        }
        """
        request_body = {"query_image_id": "test-uuid"}

        with patch('app.api.search_endpoint.search_service') as mock_service:
            mock_service.search.side_effect = RuntimeError("Computation failed")

            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )

            assert response.status_code == 500
            data = json.loads(response.data)
            assert "error" in data

    def test_search_endpoint_handles_no_embeddings_available(self, client):
        """
        Contract: 422 Unprocessable Entity - No embeddings available for model
        """
        request_body = {"query_image_id": "test-uuid", "model": "vit"}

        with patch('app.api.search_endpoint.search_service') as mock_service:
            mock_service.search.side_effect = ValueError("No embeddings available for model: vit")

            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )

            assert response.status_code == 422

    def test_search_endpoint_returns_execution_time(self, client, mock_search_service):
        """
        Contract: Response should include execution_time_ms
        """
        request_body = {"query_image_id": "test-uuid"}

        with patch('app.api.search_endpoint.search_service', mock_search_service):
            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )

            data = json.loads(response.data)
            assert "execution_time_ms" in data
            assert isinstance(data["execution_time_ms"], (int, float))
            assert data["execution_time_ms"] > 0

    def test_search_endpoint_returns_timestamp(self, client, mock_search_service):
        """
        Contract: Response should include ISO 8601 formatted search_timestamp
        """
        request_body = {"query_image_id": "test-uuid"}

        with patch('app.api.search_endpoint.search_service', mock_search_service):
            response = client.post(
                '/api/search/similar',
                data=json.dumps(request_body),
                content_type='application/json'
            )

            data = json.loads(response.data)
            assert "search_timestamp" in data
            # ISO 8601 format check (basic)
            assert "T" in data["search_timestamp"]
            assert "Z" in data["search_timestamp"]
