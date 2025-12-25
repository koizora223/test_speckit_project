# Quickstart Guide: Image Library Management and Retrieval

**Purpose**: Get the image retrieval application running quickly
**Target**: Developers and technical users
**Prerequisites**: Python 3.11+, CUDA GPU (optional but recommended)

## Installation

### System Requirements
- Python 3.11 or higher
- CUDA-compatible GPU (optional, CPU fallback available)
- 8GB+ RAM (16GB+ recommended for GPU)
- 50GB+ disk space for image libraries

### Setup Steps

1. **Clone Repository**
```bash
git clone <repository-url>
cd image-retrieval-app
```

2. **Create Virtual Environment**
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows
```

3. **Install Dependencies**
```bash
pip install -r requirements.txt
```

4. **Download Pre-trained Models**
```bash
python scripts/download_models.py
# Downloads:
# - ViT-B/16 pre-trained weights
# - ResNet-50 pre-trained weights
# - Model configuration files
```

5. **Initialize Database**
```bash
python scripts/init_db.py
# Creates SQLite database and directories
# - data/images/ (full images)
# - data/thumbnails/ (preview images)
# - data/database.db (SQLite metadata)
```

## Configuration

### Environment Variables
Create `.env` file in project root:
```bash
# Database Configuration
DATABASE_URL=sqlite:///data/database.db

# File Storage
IMAGE_STORAGE_PATH=data/images
THUMBNAIL_PATH=data/thumbnails

# Model Configuration
DEFAULT_MODEL=vit
EMBEDDING_BATCH_SIZE=32
MAX_IMAGE_SIZE_MB=50

# GPU Configuration
CUDA_AVAILABLE=true
GPU_MEMORY_FRACTION=0.8

# API Configuration
API_HOST=localhost
API_PORT=8501
MAX_CONCURRENT_UPLOADS=5
```

### Model Configuration
Edit `config/models.yaml`:
```yaml
models:
  vit:
    name: "vit_b_16"
    embedding_dim: 2048
    input_size: [224, 224]
    weights_path: "models/vit_b_16.pth"

  resnet:
    name: "resnet50"
    embedding_dim: 2048
    input_size: [224, 224]
    weights_path: "models/resnet50.pth"

similarity:
  default_threshold: 0.7
  max_results: 20
  batch_size: 100
```

## Running the Application

### Development Mode
```bash
streamlit run app.py
# Opens browser at http://localhost:8501
# Enables hot reload and debugging
```

### Production Mode
```bash
python -m streamlit run app.py --server.port 8501 --server.address 0.0.0.0
# Runs on all interfaces for network access
```

## Testing the Setup

### 1. Verify Models Load
```bash
python -c "
from app.models import ModelManager
mm = ModelManager()
print(f'ViT loaded: {mm.is_model_loaded(\"vit\")}')
print(f'ResNet loaded: {mm.is_model_loaded(\"resnet\")}')
"
# Expected: Both True
```

### 2. Test Image Upload
1. Open http://localhost:8501
2. Click "Upload Images" tab
3. Select sample images and upload
4. Verify thumbnails appear in library

### 3. Test Similarity Search
1. Go to "Search" tab
2. Select uploaded image as query
3. Choose model (ViT or ResNet)
4. Click "Find Similar Images"
5. Verify results display with similarity scores

### 4. Test Comparison View
1. From search results, click "Compare" on any image
2. Verify side-by-side view opens
3. Test zoom/pan functionality

## Sample Images for Testing

Download test dataset:
```bash
python scripts/download_sample_images.py
# Downloads 50 diverse test images:
# - Various formats (JPEG, PNG, WebP)
# - Different sizes and aspect ratios
# - Multiple categories (nature, urban, portraits)
```

## Common Issues and Solutions

### GPU Not Available
**Issue**: CUDA errors when starting
```bash
# Solution: Force CPU mode
export CUDA_VISIBLE_DEVICES=""
# or set in .env: CUDA_AVAILABLE=false
```

### Memory Errors
**Issue**: Out of memory with large images
```bash
# Solution: Reduce batch size
# In .env: EMBEDDING_BATCH_SIZE=16
# Or process images sequentially
```

### Slow Performance
**Issue**: Search takes >10 seconds
```bash
# Solutions:
# 1. Check GPU utilization with nvidia-smi
# 2. Reduce embedding dimension (if customizing)
# 3. Enable embedding caching in config
```

### File Upload Fails
**Issue**: Images not uploading
```bash
# Solutions:
# 1. Check file format (must be JPEG/PNG/GIF/WebP)
# 2. Verify file size <50MB
# 3. Check disk space in data/images/
# 4. Check write permissions
```

## Development Workflow

### Adding New Models
1. Add model to `config/models.yaml`
2. Implement model class in `app/models/`
3. Update download script to include new model
4. Test with `python scripts/test_model.py`

### Performance Optimization
1. Monitor with embedded profiling tools:
```bash
python scripts/profile_search.py --library_size 10000
# Provides timing breakdown:
# - Embedding loading
# - Similarity computation
# - Result ranking
```

### API Testing
```bash
# Upload test image
curl -X POST -F "file=@test.jpg" http://localhost:8501/api/images/upload

# Search for similar images
curl -X POST -H "Content-Type: application/json" \
-d '{"query_image_id":"uuid","model":"vit"}' \
http://localhost:8501/api/search/similar
```

## Deployment Notes

### Docker Setup
```dockerfile
FROM python:3.11-slim
# ... (see deployment/Dockerfile)
```

### Production Considerations
- **Database Migration**: Scripts for upgrading SQLite schema
- **Backup Strategy**: Automated image and metadata backup
- **Monitoring**: GPU utilization and API response times
- **Scaling**: Load balancer for multiple instances

## Support and Troubleshooting

### Log Files
- `logs/app.log`: Main application logs
- `logs/performance.log`: Search timing data
- `logs/errors.log`: Error stack traces

### Debug Mode
```bash
export DEBUG=true
streamlit run app.py
# Enables verbose logging and debug endpoints
```

## Next Steps

After successful quickstart:

1. **Load Your Images**: Upload your own image collection
2. **Experiment with Models**: Compare ViT vs ResNet results
3. **Tune Thresholds**: Adjust similarity thresholds for your use case
4. **Scale Testing**: Test with larger libraries
5. **Performance Optimization**: Monitor and optimize based on usage patterns