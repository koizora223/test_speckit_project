#!/usr/bin/env python3
"""
Download pre-trained models for Image Library Management and Retrieval.

This script downloads and sets up the required computer vision models
(ViT and ResNet) for the image retrieval system.
"""

import os
import sys
import urllib.request
import hashlib
from pathlib import Path
from typing import Dict, Optional, Tuple
import argparse

# Add app directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "app"))

from utils.logging import get_logger, handle_exceptions, log_performance
from utils.config import get_config

logger = get_logger(__name__)


class ModelDownloader:
    """Handles downloading and verification of pre-trained models."""

    def __init__(self, models_dir: str = "models"):
        """Initialize downloader with models directory."""
        self.models_dir = Path(models_dir)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.config = get_config()

    @handle_exceptions(logger)
    @log_performance("download_model")
    def download_model(self, model_name: str, url: str, expected_hash: Optional[str] = None) -> Path:
        """Download a model file with progress tracking and hash verification."""
        model_path = self.models_dir / model_name

        if model_path.exists():
            logger.info(f"Model {model_name} already exists, checking hash...")
            if self._verify_file_hash(model_path, expected_hash):
                logger.info(f"Model {model_name} hash verified, skipping download")
                return model_path
            else:
                logger.warning(f"Model {model_name} hash mismatch, re-downloading...")
                model_path.unlink()

        logger.info(f"Downloading {model_name} from {url}...")

        def progress_hook(block_num: int, block_size: int, total_size: int):
            """Progress callback for download."""
            if total_size > 0:
                downloaded = block_num * block_size
                progress = min(100.0, (downloaded / total_size) * 100.0)
                logger.info(f"Download progress: {progress:.1f}% ({downloaded}/{total_size} bytes)")

        try:
            urllib.request.urlretrieve(url, model_path, reporthook=progress_hook)
        except Exception as e:
            logger.error(f"Failed to download {model_name}: {e}")
            if model_path.exists():
                model_path.unlink()
            raise

        # Verify hash if provided
        if expected_hash and not self._verify_file_hash(model_path, expected_hash):
            model_path.unlink()
            raise ValueError(f"Hash verification failed for {model_name}")

        logger.info(f"Successfully downloaded {model_name}")
        return model_path

    def _verify_file_hash(self, file_path: Path, expected_hash: Optional[str]) -> bool:
        """Verify file SHA256 hash."""
        if not expected_hash:
            return True

        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                sha256_hash.update(chunk)

        actual_hash = sha256_hash.hexdigest()
        is_valid = actual_hash.lower() == expected_hash.lower()

        if not is_valid:
            logger.error(f"Hash mismatch for {file_path.name}: expected {expected_hash}, got {actual_hash}")

        return is_valid

    @handle_exceptions(logger)
    @log_performance("download_pytorch_models")
    def download_pytorch_models(self) -> Dict[str, Path]:
        """Download pre-trained PyTorch models using torchvision."""
        model_paths = {}

        try:
            import torch
            import torchvision.models as models

            logger.info("Downloading PyTorch models using torchvision...")

            # Download ViT model
            logger.info("Downloading ViT-B/16 model...")
            vit_model = models.vit_b_16(weights=models.ViT_B_16_Weights.DEFAULT)
            vit_path = self.models_dir / "vit_b_16.pth"
            torch.save(vit_model.state_dict(), vit_path)
            model_paths["vit"] = vit_path
            logger.info(f"ViT model saved to {vit_path}")

            # Download ResNet model
            logger.info("Downloading ResNet-50 model...")
            resnet_model = models.resnet50(weights=models.ResNet50_Weights.DEFAULT)
            resnet_path = self.models_dir / "resnet50.pth"
            torch.save(resnet_model.state_dict(), resnet_path)
            model_paths["resnet"] = resnet_path
            logger.info(f"ResNet model saved to {resnet_path}")

            # Download OSNet Re-ID model weights
            # Source: Torchreid Model Zoo (Market1501 dataset pre-trained)
            osnet_url = "https://github.com/KaiyangZhou/deep-person-reid/releases/download/v1.1.0/osnet_x1_0_market1501_256x128_amsgrad_ep150_stp60_lr0.0015_b64_fb10_v3.pth"
            logger.info("Downloading OSNet Re-ID model (Market1501 pre-trained)...")
            osnet_path = self.download_model("osnet_x1_0.pth", osnet_url)
            model_paths["osnet"] = osnet_path

        except ImportError as e:
            logger.error(f"PyTorch not available: {e}")
            raise
        except Exception as e:
            logger.error(f"Failed to download PyTorch models: {e}")
            raise

        return model_paths

    @handle_exceptions(logger)
    def download_all_models(self) -> Dict[str, Path]:
        """Download all required models."""
        logger.info("Starting model download process...")

        models = {}

        # Download PyTorch models
        try:
            pytorch_models = self.download_pytorch_models()
            models.update(pytorch_models)
        except Exception as e:
            logger.error(f"Failed to download PyTorch models: {e}")
            # Continue with other models if possible

        # Log summary
        logger.info(f"Model download completed. Downloaded models: {list(models.keys())}")

        # Verify models exist
        missing_models = []
        for model_name in self.config.get_all_models():
            if model_name not in models:
                missing_models.append(model_name)

        if missing_models:
            logger.warning(f"Missing models: {missing_models}")
        else:
            logger.info("All required models downloaded successfully")

        return models

    @handle_exceptions(logger)
    def verify_models(self) -> Dict[str, bool]:
        """Verify all required models are present and valid."""
        verification_results = {}

        for model_name in self.config.get_all_models():
            model_config = self.config.get_model_config(model_name)
            weights_path = model_config.get("weights_path")

            if not weights_path:
                logger.warning(f"No weights path configured for model {model_name}")
                verification_results[model_name] = False
                continue

            model_path = self.models_dir / Path(weights_path).name
            if not model_path.exists():
                logger.warning(f"Model file not found: {model_path}")
                verification_results[model_name] = False
                continue

            # Try to load model to verify it's valid
            try:
                import torch
                model_data = torch.load(model_path, map_location='cpu')
                logger.info(f"Model {model_name} verified successfully")
                verification_results[model_name] = True
            except Exception as e:
                logger.error(f"Failed to load model {model_name}: {e}")
                verification_results[model_name] = False

        return verification_results


def main() -> None:
    """Main function for model download script."""
    parser = argparse.ArgumentParser(description="Download pre-trained models for image retrieval")
    parser.add_argument(
        "--models-dir",
        default="models",
        help="Directory to store model files"
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Only verify existing models, don't download"
    )
    parser.add_argument(
        "--model",
        help="Download only a specific model (vit or resnet)"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    # Setup logging
    import logging
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(level=level, format='%(asctime)s - %(levelname)s - %(message)s')

    try:
        downloader = ModelDownloader(args.models_dir)

        if args.verify_only:
            results = downloader.verify_models()
            print("\nModel Verification Results:")
            for model_name, is_valid in results.items():
                status = "✓" if is_valid else "✗"
                print(f"  {status} {model_name}")
        else:
            if args.model:
                # Download specific model
                logger.info(f"Downloading specific model: {args.model}")
                # This would need to be implemented for specific model download
                raise NotImplementedError("Specific model download not yet implemented")
            else:
                # Download all models
                models = downloader.download_all_models()
                print(f"\nDownloaded {len(models)} models:")
                for model_name, path in models.items():
                    print(f"  - {model_name}: {path}")

                # Verify after download
                results = downloader.verify_models()
                print("\nVerification Results:")
                for model_name, is_valid in results.items():
                    status = "✓" if is_valid else "✗"
                    print(f"  {status} {model_name}")

    except Exception as e:
        logger.error(f"Model download failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()