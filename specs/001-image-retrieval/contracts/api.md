# API Contracts: Image Library Management and Retrieval

**Purpose**: Define REST API endpoints for image library operations
**Created**: 2025-11-04
**Format**: REST API with JSON responses

## Authentication
All endpoints require session-based authentication (except health check).

## Endpoints

### Image Management

#### Upload Image
```
POST /api/images/upload
Content-Type: multipart/form-data

Request Body:
- file: Binary image data (required)
- model: String, optional, "vit" or "resnet" (default: "vit")
- tags: JSON array, optional, user-defined tags

Response (201 Created):
{
  "id": "uuid-string",
  "filename": "example.jpg",
  "file_size": 1024000,
  "mime_type": "image/jpeg",
  "width": 1920,
  "height": 1080,
  "upload_timestamp": "2025-11-04T10:30:00Z",
  "model_used": "vit",
  "embedding_dimension": 2048,
  "thumbnail_path": "/thumbnails/uuid-thumb.jpg",
  "tags": ["sunset", "landscape"]
}

Error Responses:
- 400 Bad Request: Invalid file format or size
- 413 Payload Too Large: File exceeds size limit
- 500 Internal Server Error: Processing failed
}
```

#### List Images
```
GET /api/images?page=1&limit=20&sort=upload_timestamp&order=desc

Query Parameters:
- page: Integer, default 1
- limit: Integer, 1-100, default 20
- sort: String, allowed ["upload_timestamp", "filename", "file_size"]
- order: String, allowed ["asc", "desc"], default "desc"

Response (200 OK):
{
  "images": [
    {
      "id": "uuid-string",
      "filename": "example.jpg",
      "file_size": 1024000,
      "mime_type": "image/jpeg",
      "width": 1920,
      "height": 1080,
      "upload_timestamp": "2025-11-04T10:30:00Z",
      "model_used": "vit",
      "thumbnail_path": "/thumbnails/uuid-thumb.jpg",
      "tags": ["sunset", "landscape"]
    }
  ],
  "pagination": {
    "page": 1,
    "limit": 20,
    "total": 150,
    "total_pages": 8
  }
}
```

#### Get Image Details
```
GET /api/images/{image_id}

Response (200 OK):
{
  "id": "uuid-string",
  "filename": "example.jpg",
  "filepath": "/images/uuid.jpg",
  "file_size": 1024000,
  "mime_type": "image/jpeg",
  "width": 1920,
  "height": 1080,
  "upload_timestamp": "2025-11-04T10:30:00Z",
  "model_used": "vit",
  "embedding_dimension": 2048,
  "thumbnail_path": "/thumbnails/uuid-thumb.jpg",
  "full_image_url": "/api/images/{image_id}/download",
  "tags": ["sunset", "landscape"]
}

Error Responses:
- 404 Not Found: Image not found
}
```

#### Download Image
```
GET /api/images/{image_id}/download
Accept: image/*

Response (200 OK):
- Binary image data with appropriate Content-Type header

Error Responses:
- 404 Not Found: Image not found
}
```

#### Delete Image
```
DELETE /api/images/{image_id}

Response (204 No Content): Image successfully deleted

Error Responses:
- 404 Not Found: Image not found
- 409 Conflict: Cannot delete image used in active query
}
```

### Search Operations

#### Similarity Search
```
POST /api/search/similar
Content-Type: application/json

Request Body:
{
  "query_image_id": "uuid-string",
  "model": "vit",  // optional, "vit" or "resnet"
  "similarity_threshold": 0.7,  // optional, 0.0-1.0
  "max_results": 10  // optional, 1-100
}

Response (200 OK):
{
  "query_id": "uuid-string",
  "model_used": "vit",
  "similarity_threshold": 0.7,
  "max_results": 10,
  "execution_time_ms": 1250,
  "search_timestamp": "2025-11-04T10:35:00Z",
  "results": [
    {
      "result_image_id": "uuid-string-2",
      "similarity_score": 0.95,
      "rank": 1,
      "thumbnail_url": "/thumbnails/uuid-string-2-thumb.jpg",
      "filename": "similar-image.jpg"
    },
    {
      "result_image_id": "uuid-string-3",
      "similarity_score": 0.87,
      "rank": 2,
      "thumbnail_url": "/thumbnails/uuid-string-3-thumb.jpg",
      "filename": "another-similar.jpg"
    }
  ]
}

Error Responses:
- 400 Bad Request: Invalid parameters
- 404 Not Found: Query image not found
- 422 Unprocessable Entity: No embeddings available for model
- 500 Internal Server Error: Search computation failed
}
```

#### Comparison View
```
GET /api/comparison/{query_image_id}?results={result_id_1,result_id_2,...}

Query Parameters:
- results: Comma-separated list of result image IDs (max 10)

Response (200 OK):
{
  "query_image": {
    "id": "uuid-string",
    "full_image_url": "/api/images/{query_image_id}/download",
    "filename": "query-image.jpg",
    "width": 1920,
    "height": 1080
  },
  "result_images": [
    {
      "id": "uuid-string-2",
      "full_image_url": "/api/images/{result_image_id}/download",
      "filename": "result-image-2.jpg",
      "similarity_score": 0.95,
      "rank": 1,
      "width": 1920,
      "height": 1080
    }
  ],
  "comparison_timestamp": "2025-11-04T10:40:00Z"
}

Error Responses:
- 400 Bad Request: Too many result images requested
- 404 Not Found: Query or result image not found
}
```

### System Operations

#### Health Check
```
GET /api/health

Response (200 OK):
{
  "status": "healthy",
  "timestamp": "2025-11-04T10:45:00Z",
  "version": "1.0.0",
  "models_available": ["vit", "resnet"],
  "gpu_available": true,
  "total_images": 1250,
  "storage_used_mb": 2048
}
```

#### Model Switch
```
POST /api/model/switch
Content-Type: application/json

Request Body:
{
  "model": "resnet"  // "vit" or "resnet"
}

Response (200 OK):
{
  "active_model": "resnet",
  "embedding_dimension": 2048,
  "switch_timestamp": "2025-11-04T10:50:00Z"
}

Error Responses:
- 400 Bad Request: Invalid model specified
- 503 Service Unavailable: Model loading failed
}
```

## Error Response Format

All error responses follow consistent format:
```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error description",
    "timestamp": "2025-11-04T10:55:00Z",
    "request_id": "uuid-string-for-tracing"
  }
}
```

## Rate Limiting

- Upload endpoints: 10 requests per minute per user
- Search endpoints: 60 requests per minute per user
- Other endpoints: 100 requests per minute per user

## File Upload Limits

- Max file size: 50MB per image
- Supported formats: JPEG, PNG, GIF, WebP
- Max concurrent uploads: 5 per user