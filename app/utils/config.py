"""
Configuration management for Image Library Management and Retrieval.

This module provides centralized configuration handling with environment
variable support and validation for all application settings.
"""

import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, List
from dotenv import load_dotenv

# Load environment variables from .env file if it exists
load_dotenv()


class Config:
    """Central configuration class with environment variable support."""

    def __init__(self, config_file: Optional[str] = None):
        """Initialize configuration with optional YAML config file."""
        self._config_file = config_file or "config/models.yaml"
        self._yaml_config: Dict[str, Any] = {}
        self._load_yaml_config()

    def _load_yaml_config(self) -> None:
        """Load configuration from YAML file if it exists."""
        config_path = Path(self._config_file)
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    self._yaml_config = yaml.safe_load(f) or {}
            except Exception as e:
                print(f"Warning: Could not load config file {self._config_file}: {e}")
                self._yaml_config = {}

    @property
    def database_url(self) -> str:
        """Get database connection URL."""
        return os.getenv("DATABASE_URL", "sqlite:///data/database.db")

    @property
    def image_storage_path(self) -> str:
        """Get image storage directory path."""
        return os.getenv("IMAGE_STORAGE_PATH", "data/images")

    @property
    def thumbnail_path(self) -> str:
        """Get thumbnail storage directory path."""
        return os.getenv("THUMBNAIL_PATH", "data/thumbnails")

    @property
    def default_model(self) -> str:
        """Get default computer vision model."""
        return os.getenv("DEFAULT_MODEL", "vit")

    @property
    def embedding_batch_size(self) -> int:
        """Get embedding generation batch size."""
        return int(os.getenv("EMBEDDING_BATCH_SIZE", "32"))

    @property
    def max_image_size_mb(self) -> int:
        """Get maximum image file size in MB."""
        return int(os.getenv("MAX_IMAGE_SIZE_MB", "50"))

    @property
    def cuda_available(self) -> bool:
        """Check if CUDA GPU acceleration is available."""
        return os.getenv("CUDA_AVAILABLE", "true").lower() == "true"

    @property
    def gpu_memory_fraction(self) -> float:
        """Get GPU memory fraction to use."""
        return float(os.getenv("GPU_MEMORY_FRACTION", "0.8"))

    @property
    def api_host(self) -> str:
        """Get API server host."""
        return os.getenv("API_HOST", "localhost")

    @property
    def api_port(self) -> int:
        """Get API server port."""
        return int(os.getenv("API_PORT", "8501"))

    @property
    def max_concurrent_uploads(self) -> int:
        """Get maximum concurrent uploads per user."""
        return int(os.getenv("MAX_CONCURRENT_UPLOADS", "5"))

    @property
    def supported_image_formats(self) -> List[str]:
        """Get list of supported image formats."""
        formats = os.getenv("SUPPORTED_IMAGE_FORMATS", "JPEG,PNG,GIF,WebP")
        return [f.strip().lower() for f in formats.split(",")]

    @property
    def similarity_threshold(self) -> float:
        """Get default similarity threshold."""
        return float(os.getenv("DEFAULT_SIMILARITY_THRESHOLD", "0.7"))

    @property
    def max_search_results(self) -> int:
        """Get maximum search results to return."""
        return int(os.getenv("MAX_SEARCH_RESULTS", "20"))

    @property
    def thumbnail_size(self) -> tuple[int, int]:
        """Get thumbnail size (width, height)."""
        width = int(os.getenv("THUMBNAIL_WIDTH", "200"))
        height = int(os.getenv("THUMBNAIL_HEIGHT", "200"))
        return (width, height)

    # Model configuration from YAML
    def get_model_config(self, model_name: str) -> Dict[str, Any]:
        """Get configuration for a specific model."""
        models = self._yaml_config.get("models", {})
        return models.get(model_name, {})

    def get_all_models(self) -> List[str]:
        """Get list of all configured models."""
        models = self._yaml_config.get("models", {})
        return list(models.keys())

    def get_model_embedding_dim(self, model_name: str) -> Optional[int]:
        """Get embedding dimension for a model."""
        config = self.get_model_config(model_name)
        return config.get("embedding_dim")

    def get_model_weights_path(self, model_name: str) -> Optional[str]:
        """Get weights file path for a model."""
        config = self.get_model_config(model_name)
        return config.get("weights_path")

    def get_model_input_size(self, model_name: str) -> Optional[tuple[int, int]]:
        """Get input size for a model."""
        config = self.get_model_config(model_name)
        input_size = config.get("input_size")
        if input_size and isinstance(input_size, list) and len(input_size) == 2:
            return tuple(input_size)
        return None

    # Validation methods
    def is_valid_model(self, model_name: str) -> bool:
        """Check if a model name is valid and configured."""
        return model_name in self.get_all_models()

    def is_supported_format(self, mime_type: str) -> bool:
        """Check if an image format is supported."""
        # Extract format from MIME type (e.g., "image/jpeg" -> "jpeg")
        if "/" in mime_type:
            format_part = mime_type.split("/")[-1].lower()
        else:
            format_part = mime_type.lower()
        return format_part in self.supported_image_formats

    # Convenience method for getting all config as dict
    def to_dict(self) -> Dict[str, Any]:
        """Convert all configuration to a dictionary."""
        return {
            "database_url": self.database_url,
            "image_storage_path": self.image_storage_path,
            "thumbnail_path": self.thumbnail_path,
            "default_model": self.default_model,
            "embedding_batch_size": self.embedding_batch_size,
            "max_image_size_mb": self.max_image_size_mb,
            "cuda_available": self.cuda_available,
            "gpu_memory_fraction": self.gpu_memory_fraction,
            "api_host": self.api_host,
            "api_port": self.api_port,
            "max_concurrent_uploads": self.max_concurrent_uploads,
            "supported_image_formats": self.supported_image_formats,
            "similarity_threshold": self.similarity_threshold,
            "max_search_results": self.max_search_results,
            "thumbnail_size": self.thumbnail_size,
            "models": self._yaml_config.get("models", {}),
        }

    def create_directories(self) -> None:
        """Create necessary directories based on configuration."""
        directories = [
            self.image_storage_path,
            self.thumbnail_path,
            Path(self.image_storage_path).parent / "models",
            "config",
            "logs",
        ]

        for directory in directories:
            Path(directory).mkdir(parents=True, exist_ok=True)


# Global configuration instance
_config: Optional[Config] = None


def get_config() -> Config:
    """Get global configuration instance."""
    global _config
    if _config is None:
        _config = Config()
    return _config


def initialize_config(config_file: Optional[str] = None) -> None:
    """Initialize configuration with optional config file."""
    global _config
    _config = Config(config_file)
    _config.create_directories()