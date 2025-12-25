# Data Model: Image Library Management and Retrieval

**Purpose**: Define entities and relationships for image library system
**Created**: 2025-11-04

## Entities

### Image
Represents an uploaded image in the library with metadata and extracted features.

**Attributes**:
- `id`: Unique identifier (UUID)
- `filename`: Original filename string
- `filepath`: Storage path string
- `file_size`: File size in bytes
- `mime_type`: Image format (JPEG, PNG, GIF, WebP)
- `width`: Image width in pixels
- `height`: Image height in pixels
- `upload_timestamp`: ISO 8601 datetime
- `model_used`: CV model used for embedding (ViT, ResNet)
- `embedding_vector`: Serialized embedding data (numpy array)
- `embedding_dimension`: Embedding vector size (depends on model)
- `thumbnail_path`: Path to generated thumbnail
- `tags`: Optional user-defined tags (JSON array)

**Validation Rules**:
- File must be valid image format (JPEG, PNG, GIF, WebP)
- File size must be < 50MB (configurable)
- Width and height must be > 0 pixels
- Embedding vector must match model's expected dimension
- Filename must be unique within library

### SearchQuery
Represents a similarity search request and results.

**Attributes**:
- `id`: Unique identifier (UUID)
- `query_image_id`: Reference to Image used as query
- `model_used`: CV model used for comparison
- `similarity_threshold`: Minimum similarity score (0.0-1.0)
- `max_results`: Maximum number of results to return
- `search_timestamp`: ISO 8601 datetime
- `execution_time_ms`: Search execution time

**Validation Rules**:
- Query image must exist in library
- Similarity threshold must be between 0.0 and 1.0
- Max results must be between 1 and 100

### SearchResult
Represents a single similarity search result.

**Attributes**:
- `query_id`: Reference to SearchQuery
- `result_image_id`: Reference to Image
- `similarity_score`: Cosine similarity score (0.0-1.0)
- `rank`: Position in results (1-based)

**Validation Rules**:
- Similarity score must be between 0.0 and 1.0
- Rank must be positive integer
- Result image must be different from query image

## Relationships

```
Image (1) ←→ (N) SearchResult
SearchQuery (1) ←→ (N) SearchResult
SearchQuery (N) ←→ (1) Image (query)
```

## State Transitions

### Image Upload Flow
```
Upload Initiated → Validating Format → Processing Image →
Generating Embedding → Storing File → Completed
                    ↓                    ↓               ↓
                 Invalid Format        Processing Error   Storage Error
                    ↓                    ↓               ↓
                 Rejected Upload        Retry Upload      Retry Upload
```

### Search Flow
```
Search Initiated → Loading Embeddings → Computing Similarity →
Ranking Results → Returning Results
                   ↓                   ↓                ↓
             Embedding Load Error     Computation Error   Ranking Error
                   ↓                   ↓                ↓
              Search Failed          Search Failed     Search Failed
```

## Data Access Patterns

### Write Operations
- **Image Upload**: File write + metadata insert + embedding generation
- **Image Delete**: File delete + metadata remove + embedding cleanup
- **Batch Processing**: Multiple embeddings generated in parallel

### Read Operations
- **Library Browse**: Metadata-only queries, file access on demand
- **Similarity Search**: Embedding lookup + vector comparison
- **Thumbnail Display**: Thumbnail file access
- **Full Image Display**: Full-resolution file access

## Performance Considerations

### Indexing Strategy
- **Embedding Index**: In-memory numpy array for fast similarity computation
- **Metadata Index**: SQLite with indexes on upload_timestamp, filename
- **File Organization**: Date-based folder structure for efficient access

### Memory Management
- **Embedding Loading**: Lazy load by model type
- **Image Loading**: Load thumbnails first, full images on demand
- **Batch Processing**: Limit concurrent embeddings to GPU memory

## Scaling Considerations

### Current Scale (10,000 images)
- **Memory**: ~2GB for all embeddings (assuming 2048-dim vectors)
- **Storage**: ~10GB for images + 100MB for thumbnails
- **Search Time**: <5 seconds with GPU acceleration

### Target Scale (50,000 images)
- **Memory**: ~10GB for all embeddings
- **Storage**: ~50GB for images + 500MB for thumbnails
- **Search Time**: <10 seconds with GPU acceleration
- **Solutions**: Implement embedding pagination or approximate search