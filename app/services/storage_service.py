"""
Storage service for Image Library Management and Retrieval.

This module provides file system operations, directory management,
and storage utilities for image library system.
"""

import os
import shutil
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

from utils.config import get_config
from utils.logging import get_logger, handle_exceptions, log_performance, StorageError

logger = get_logger(__name__)


class StorageService:
    """Service for file system storage operations."""

    def __init__(self):
        """Initialize storage service."""
        self.config = get_config()
        self._ensure_directories()

    def _ensure_directories(self) -> None:
        """Ensure all required directories exist."""
        directories = [
            self.config.image_storage_path,
            self.config.thumbnail_path,
            'models',
            'config',
            'logs'
        ]

        for directory in directories:
            dir_path = Path(directory)
            try:
                dir_path.mkdir(parents=True, exist_ok=True)
                logger.debug(f"Directory ensured: {dir_path}")
            except Exception as e:
                raise StorageError(f"Failed to create directory {dir_path}: {e}", str(dir_path), "mkdir")

    @handle_exceptions(logger)
    @log_performance("store_file")
    def store_file(self, file_data: bytes, filename: str,
                  directory: str = None) -> Dict[str, Any]:
        """Store file data with unique filename."""
        if directory is None:
            directory = self.config.image_storage_path

        # Ensure directory exists
        dir_path = Path(directory)
        dir_path.mkdir(parents=True, exist_ok=True)

        # Generate unique filename if needed
        final_filename = self._ensure_unique_filename(filename, dir_path)
        file_path = dir_path / final_filename

        try:
            # Store file
            with open(file_path, 'wb') as f:
                f.write(file_data)

            # Calculate file hash
            file_hash = self._calculate_file_hash(file_data)

            result = {
                'filename': final_filename,
                'filepath': str(file_path),
                'size': len(file_data),
                'hash': file_hash,
                'created_at': datetime.utcnow().isoformat() + 'Z'
            }

            logger.info(f"File stored: {final_filename} ({len(file_data)} bytes)")
            return result

        except Exception as e:
            raise StorageError(f"Failed to store file {final_filename}: {e}", str(file_path), "write")

    @handle_exceptions(logger)
    @log_performance("read_file")
    def read_file(self, file_path: str) -> Optional[bytes]:
        """Read file data."""
        path = Path(file_path)

        if not path.exists():
            logger.warning(f"File not found: {file_path}")
            return None

        try:
            with open(path, 'rb') as f:
                file_data = f.read()

            logger.debug(f"File read: {file_path} ({len(file_data)} bytes)")
            return file_data

        except Exception as e:
            raise StorageError(f"Failed to read file {file_path}: {e}", file_path, "read")

    @handle_exceptions(logger)
    @log_performance("delete_file")
    def delete_file(self, file_path: str) -> bool:
        """Delete file from storage."""
        path = Path(file_path)

        if not path.exists():
            logger.warning(f"File not found for deletion: {file_path}")
            return False

        try:
            path.unlink()
            logger.info(f"File deleted: {file_path}")
            return True

        except Exception as e:
            raise StorageError(f"Failed to delete file {file_path}: {e}", file_path, "delete")

    @handle_exceptions(logger)
    @log_performance("move_file")
    def move_file(self, source_path: str, destination_path: str) -> bool:
        """Move file from source to destination."""
        src = Path(source_path)
        dst = Path(destination_path)

        if not src.exists():
            logger.warning(f"Source file not found: {source_path}")
            return False

        try:
            # Ensure destination directory exists
            dst.parent.mkdir(parents=True, exist_ok=True)

            # Move file
            shutil.move(str(src), str(dst))

            logger.info(f"File moved: {source_path} -> {destination_path}")
            return True

        except Exception as e:
            raise StorageError(f"Failed to move file {source_path}: {e}", source_path, "move")

    @handle_exceptions(logger)
    @log_performance("copy_file")
    def copy_file(self, source_path: str, destination_path: str) -> bool:
        """Copy file from source to destination."""
        src = Path(source_path)
        dst = Path(destination_path)

        if not src.exists():
            logger.warning(f"Source file not found: {source_path}")
            return False

        try:
            # Ensure destination directory exists
            dst.parent.mkdir(parents=True, exist_ok=True)

            # Copy file
            shutil.copy2(str(src), str(dst))

            logger.info(f"File copied: {source_path} -> {destination_path}")
            return True

        except Exception as e:
            raise StorageError(f"Failed to copy file {source_path}: {e}", source_path, "copy")

    @handle_exceptions(logger)
    @log_performance("list_directory")
    def list_directory(self, directory: str = None, pattern: str = "*") -> List[Dict[str, Any]]:
        """List files in directory with metadata."""
        if directory is None:
            directory = self.config.image_storage_path

        dir_path = Path(directory)

        if not dir_path.exists():
            logger.warning(f"Directory not found: {directory}")
            return []

        try:
            files = []
            for file_path in dir_path.glob(pattern):
                if file_path.is_file():
                    stat = file_path.stat()

                    files.append({
                        'name': file_path.name,
                        'path': str(file_path),
                        'size': stat.st_size,
                        'created_at': datetime.fromtimestamp(stat.st_ctime).isoformat() + 'Z',
                        'modified_at': datetime.fromtimestamp(stat.st_mtime).isoformat() + 'Z',
                        'extension': file_path.suffix.lower()
                    })

            logger.debug(f"Listed {len(files)} files in {directory}")
            return files

        except Exception as e:
            raise StorageError(f"Failed to list directory {directory}: {e}", directory, "list")

    @handle_exceptions(logger)
    @log_performance("get_storage_info")
    def get_storage_info(self, directory: str = None) -> Dict[str, Any]:
        """Get storage information for directory."""
        if directory is None:
            directory = self.config.image_storage_path

        dir_path = Path(directory)

        if not dir_path.exists():
            return {
                'total_size': 0,
                'file_count': 0,
                'directory_exists': False
            }

        try:
            total_size = 0
            file_count = 0

            for file_path in dir_path.rglob('*'):
                if file_path.is_file():
                    total_size += file_path.stat().st_size
                    file_count += 1

            return {
                'total_size': total_size,
                'size_mb': round(total_size / (1024 * 1024), 2),
                'file_count': file_count,
                'directory_exists': True,
                'directory_path': str(dir_path)
            }

        except Exception as e:
            raise StorageError(f"Failed to get storage info {directory}: {e}", directory, "info")

    @handle_exceptions(logger)
    @log_performance("cleanup_temp_files")
    def cleanup_temp_files(self, directory: str = None, max_age_hours: int = 24) -> int:
        """Clean up temporary files older than specified age."""
        if directory is None:
            directory = self.config.image_storage_path

        dir_path = Path(directory)
        if not dir_path.exists():
            return 0

        try:
            import time
            current_time = time.time()
            cutoff_time = current_time - (max_age_hours * 3600)
            deleted_count = 0

            for file_path in dir_path.rglob('*tmp*'):
                if file_path.is_file():
                    if file_path.stat().st_mtime < cutoff_time:
                        file_path.unlink()
                        deleted_count += 1
                        logger.debug(f"Deleted temp file: {file_path}")

            logger.info(f"Cleaned up {deleted_count} temporary files")
            return deleted_count

        except Exception as e:
            raise StorageError(f"Failed to cleanup temp files {directory}: {e}", directory, "cleanup")

    @handle_exceptions(logger)
    @log_performance("validate_file_integrity")
    def validate_file_integrity(self, file_path: str, expected_hash: str = None) -> Dict[str, Any]:
        """Validate file integrity and calculate hash."""
        path = Path(file_path)

        if not path.exists():
            return {
                'exists': False,
                'valid': False,
                'error': 'File not found'
            }

        try:
            with open(path, 'rb') as f:
                file_data = f.read()

            # Calculate file hash
            actual_hash = self._calculate_file_hash(file_data)

            # Validate against expected hash if provided
            is_valid = True
            error_msg = None

            if expected_hash and actual_hash != expected_hash:
                is_valid = False
                error_msg = f"Hash mismatch: expected {expected_hash}, got {actual_hash}"

            return {
                'exists': True,
                'valid': is_valid,
                'hash': actual_hash,
                'size': len(file_data),
                'error': error_msg
            }

        except Exception as e:
            return {
                'exists': True,
                'valid': False,
                'error': str(e)
            }

    @handle_exceptions(logger)
    @log_performance("create_backup")
    def create_backup(self, source_directory: str, backup_suffix: str = None) -> str:
        """Create backup of directory."""
        if backup_suffix is None:
            backup_suffix = datetime.utcnow().strftime("%Y%m%d_%H%M%S")

        src_path = Path(source_directory)
        if not src_path.exists():
            raise StorageError(f"Source directory not found: {source_directory}", source_directory, "backup")

        backup_path = src_path.parent / f"{src_path.name}_backup_{backup_suffix}"

        try:
            if backup_path.exists():
                shutil.rmtree(str(backup_path))

            shutil.copytree(str(src_path), str(backup_path))

            logger.info(f"Backup created: {backup_path}")
            return str(backup_path)

        except Exception as e:
            raise StorageError(f"Failed to create backup: {e}", source_directory, "backup")

    def _ensure_unique_filename(self, filename: str, directory: Path) -> str:
        """Generate unique filename in directory."""
        path = Path(directory) / filename

        if not path.exists():
            return filename

        name, ext = path.stem, path.suffix
        counter = 1

        while True:
            new_filename = f"{name}_{counter}{ext}"
            new_path = Path(directory) / new_filename

            if not new_path.exists():
                return new_filename

            counter += 1

    def _calculate_file_hash(self, file_data: bytes) -> str:
        """Calculate SHA256 hash of file data."""
        return hashlib.sha256(file_data).hexdigest()

    @handle_exceptions(logger)
    def get_directory_stats(self, directory: str = None) -> Dict[str, Any]:
        """Get detailed directory statistics."""
        if directory is None:
            directory = self.config.image_storage_path

        dir_path = Path(directory)

        if not dir_path.exists():
            return {'exists': False}

        try:
            stats = {
                'files_by_extension': {},
                'total_files': 0,
                'total_size': 0,
                'largest_file': None,
                'smallest_file': None,
                'oldest_file': None,
                'newest_file': None
            }

            current_time = datetime.utcnow()

            for file_path in dir_path.rglob('*'):
                if file_path.is_file():
                    stat = file_path.stat()
                    size = stat.st_size
                    ext = file_path.suffix.lower() or 'no_extension'
                    mtime = datetime.fromtimestamp(stat.st_mtime)

                    # Update counts
                    stats['files_by_extension'][ext] = stats['files_by_extension'].get(ext, 0) + 1
                    stats['total_files'] += 1
                    stats['total_size'] += size

                    # Track extremes
                    if stats['largest_file'] is None or size > stats['largest_file']['size']:
                        stats['largest_file'] = {'name': file_path.name, 'size': size}

                    if stats['smallest_file'] is None or size < stats['smallest_file']['size']:
                        stats['smallest_file'] = {'name': file_path.name, 'size': size}

                    if stats['oldest_file'] is None or mtime < stats['oldest_file']['modified']:
                        stats['oldest_file'] = {'name': file_path.name, 'modified': mtime}

                    if stats['newest_file'] is None or mtime > stats['newest_file']['modified']:
                        stats['newest_file'] = {'name': file_path.name, 'modified': mtime}

            return stats

        except Exception as e:
            raise StorageError(f"Failed to get directory stats {directory}: {e}", directory, "stats")