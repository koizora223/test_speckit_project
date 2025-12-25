"""
Contract tests for comparison endpoint.

Tests verify that the /api/comparison/{query_image_id} endpoint conforms to the API contract
specified in contracts/api.md.
"""

import json
import pytest
from unittest.mock import Mock, patch


class TestComparisonEndpointContract:
    """Contract tests for GET /api/comparison/{query_image_id} endpoint"""

    @pytest.fixture
    def mock_comparison_service(self):
        """Mock the comparison service for testing"""
        mock_service = Mock()
        mock_service.get_comparison_data.return_value = {
            "query_image": {
                "id": "query-uuid",
                "full_image_url": "/api/images/query-uuid/download",
                "filename": "query-image.jpg",
                "width": 1920,
                "height": 1080
            },
            "result_images": [
                {
                    "id": "result-uuid-1",
                    "full_image_url": "/api/images/result-uuid-1/download",
                    "filename": "result-image-1.jpg",
                    "similarity_score": 0.95,
                    "rank": 1,
                    "width": 1920,
                    "height": 1080
                },
                {
                    "id": "result-uuid-2",
                    "full_image_url": "/api/images/result-uuid-2/download",
                    "filename": "result-image-2.jpg",
                    "similarity_score": 0.87,
                    "rank": 2,
                    "width": 1920,
                    "height": 1080
                }
            ],
            "comparison_timestamp": "2025-11-04T10:40:00Z"
        }
        return mock_service

    @pytest.fixture
    def client(self):
        """Create test client for the API"""
        # This would be replaced with actual Streamlit test client
        from app.main import app
        return app.test_client()

    def test_comparison_endpoint_accepts_valid_request(self, client, mock_comparison_service):
        """
        Contract: GET /api/comparison/{query_image_id} should accept valid request

        Query Parameters:
        - results: Comma-separated list of result image IDs (max 10)
        """
        query_image_id = "query-uuid"
        result_ids = "result-uuid-1,result-uuid-2"

        with patch('app.api.comparison_endpoint.comparison_service', mock_comparison_service):
            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            assert response.status_code == 200
            mock_comparison_service.get_comparison_data.assert_called_once_with(
                query_image_id="query-uuid",
                result_ids=["result-uuid-1", "result-uuid-2"]
            )

    def test_comparison_endpoint_returns_valid_response_structure(self, client, mock_comparison_service):
        """
        Contract: Response should match the specified structure

        Expected Response (200 OK):
        {
            "query_image": {
                "id": "uuid-string",
                "full_image_url": "/api/images/{query_image_id}/download",
                "filename": "query-image.jpg",
                "width": 1920,
                "height": 1080
            },
            "result_images": [...],
            "comparison_timestamp": "2025-11-04T10:40:00Z"
        }
        """
        query_image_id = "query-uuid"
        result_ids = "result-uuid-1,result-uuid-2"

        with patch('app.api.comparison_endpoint.comparison_service', mock_comparison_service):
            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            assert response.status_code == 200
            import json
            data = json.loads(response.data)

            # Verify required fields
            assert "query_image" in data
            assert "result_images" in data
            assert "comparison_timestamp" in data

            # Verify query_image structure
            query_image = data["query_image"]
            assert "id" in query_image
            assert "full_image_url" in query_image
            assert "filename" in query_image
            assert "width" in query_image
            assert "height" in query_image

    def test_comparison_endpoint_returns_result_images_with_required_fields(self, client, mock_comparison_service):
        """
        Contract: Each result image should have required fields

        Expected result image item:
        {
            "id": "uuid-string",
            "full_image_url": "/api/images/{result_image_id}/download",
            "filename": "result-image.jpg",
            "similarity_score": 0.95,
            "rank": 1,
            "width": 1920,
            "height": 1080
        }
        """
        query_image_id = "query-uuid"
        result_ids = "result-uuid-1,result-uuid-2"

        with patch('app.api.comparison_endpoint.comparison_service', mock_comparison_service):
            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            data = json.loads(response.data)
            result_images = data["result_images"]
            assert len(result_images) > 0

            result_image = result_images[0]
            assert "id" in result_image
            assert "full_image_url" in result_image
            assert "filename" in result_image
            assert "similarity_score" in result_image
            assert "rank" in result_image
            assert "width" in result_image
            assert "height" in result_image

    def test_comparison_endpoint_rejects_too_many_results(self, client):
        """
        Contract: 400 Bad Request - Too many result images requested

        Error Response:
        {
            "error": {
                "code": "ERROR_CODE",
                "message": "Too many result images requested",
                "timestamp": "2025-11-04T10:55:00Z",
                "request_id": "uuid-string"
            }
        }
        """
        query_image_id = "query-uuid"
        # Generate more than 10 result IDs
        result_ids = ",".join([f"result-uuid-{i}" for i in range(15)])

        with patch('app.api.comparison_endpoint.comparison_service') as mock_service:
            mock_service.get_comparison_data.side_effect = ValueError("Too many result images requested (max 10)")

            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            assert response.status_code == 400
            data = json.loads(response.data)
            assert "error" in data
            assert "message" in data["error"]

    def test_comparison_endpoint_rejects_missing_query_image(self, client):
        """
        Contract: 404 Not Found - Query image not found
        """
        query_image_id = "nonexistent-query-uuid"
        result_ids = "result-uuid-1,result-uuid-2"

        with patch('app.api.comparison_endpoint.comparison_service') as mock_service:
            mock_service.get_comparison_data.side_effect = FileNotFoundError("Query image not found")

            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            assert response.status_code == 404
            data = json.loads(response.data)
            assert "error" in data
            assert "message" in data["error"]

    def test_comparison_endpoint_rejects_missing_result_image(self, client):
        """
        Contract: 404 Not Found - Result image not found
        """
        query_image_id = "query-uuid"
        result_ids = "result-uuid-1,nonexistent-result-uuid"

        with patch('app.api.comparison_endpoint.comparison_service') as mock_service:
            mock_service.get_comparison_data.side_effect = FileNotFoundError("One or more result images not found")

            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            assert response.status_code == 404
            data = json.loads(response.data)
            assert "error" in data

    def test_comparison_endpoint_validates_result_ids_parameter(self, client, mock_comparison_service):
        """
        Contract: Should validate result_ids query parameter
        """
        query_image_id = "query-uuid"

        # Test with empty result_ids (should be handled gracefully)
        with patch('app.api.comparison_endpoint.comparison_service', mock_comparison_service):
            response = client.get(f'/api/comparison/{query_image_id}?results=')
            # Should either handle empty results or return 400
            assert response.status_code in [200, 400]

    def test_comparison_endpoint_handles_single_result_image(self, client, mock_comparison_service):
        """
        Contract: Should handle single result image
        """
        query_image_id = "query-uuid"
        result_ids = "result-uuid-1"

        with patch('app.api.comparison_endpoint.comparison_service', mock_comparison_service):
            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            assert response.status_code == 200
            data = json.loads(response.data)
            assert len(data["result_images"]) == 1

    def test_comparison_endpoint_handles_maximum_result_images(self, client, mock_comparison_service):
        """
        Contract: Should handle exactly 10 result images (maximum)
        """
        query_image_id = "query-uuid"
        result_ids = ",".join([f"result-uuid-{i}" for i in range(10)])

        with patch('app.api.comparison_endpoint.comparison_service', mock_comparison_service):
            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            assert response.status_code == 200

    def test_comparison_endpoint_requires_results_parameter(self, client):
        """
        Contract: results query parameter is required
        """
        query_image_id = "query-uuid"

        with patch('app.api.comparison_endpoint.comparison_service') as mock_service:
            mock_service.get_comparison_data.side_effect = ValueError("results parameter is required")

            response = client.get(f'/api/comparison/{query_image_id}')

            assert response.status_code == 400

    def test_comparison_endpoint_returns_timestamp(self, client, mock_comparison_service):
        """
        Contract: Response should include ISO 8601 formatted comparison_timestamp
        """
        query_image_id = "query-uuid"
        result_ids = "result-uuid-1,result-uuid-2"

        with patch('app.api.comparison_endpoint.comparison_service', mock_comparison_service):
            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            data = json.loads(response.data)
            assert "comparison_timestamp" in data
            # ISO 8601 format check (basic)
            assert "T" in data["comparison_timestamp"]
            assert "Z" in data["comparison_timestamp"]

    def test_comparison_endpoint_includes_similarity_scores(self, client, mock_comparison_service):
        """
        Contract: Result images should include similarity scores from search
        """
        query_image_id = "query-uuid"
        result_ids = "result-uuid-1,result-uuid-2"

        with patch('app.api.comparison_endpoint.comparison_service', mock_comparison_service):
            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            data = json.loads(response.data)
            for result_image in data["result_images"]:
                assert "similarity_score" in result_image
                assert isinstance(result_image["similarity_score"], (int, float))
                assert 0.0 <= result_image["similarity_score"] <= 1.0

    def test_comparison_endpoint_includes_rank_information(self, client, mock_comparison_service):
        """
        Contract: Result images should include rank information
        """
        query_image_id = "query-uuid"
        result_ids = "result-uuid-1,result-uuid-2"

        with patch('app.api.comparison_endpoint.comparison_service', mock_comparison_service):
            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            data = json.loads(response.data)
            for result_image in data["result_images"]:
                assert "rank" in result_image
                assert isinstance(result_image["rank"], int)
                assert result_image["rank"] >= 1

    def test_comparison_endpoint_provides_full_image_urls(self, client, mock_comparison_service):
        """
        Contract: Should provide full_image_url for downloading full resolution images
        """
        query_image_id = "query-uuid"
        result_ids = "result-uuid-1,result-uuid-2"

        with patch('app.api.comparison_endpoint.comparison_service', mock_comparison_service):
            response = client.get(f'/api/comparison/{query_image_id}?results={result_ids}')

            data = json.loads(response.data)
            # Check query image
            assert data["query_image"]["full_image_url"] == f"/api/images/{query_image_id}/download"
            # Check result images
            for i, result_image in enumerate(data["result_images"], 1):
                expected_url = f"/api/images/result-uuid-{i}/download"
                assert result_image["full_image_url"] == expected_url
