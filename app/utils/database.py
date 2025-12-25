"""
Database setup and management for Image Library Management and Retrieval.

This module provides SQLite database initialization, schema management,
and connection handling for the image library system.
"""

import sqlite3
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path


class DatabaseManager:
    """Manages SQLite database operations for the image library."""

    def __init__(self, db_path: str = "data/database.db"):
        """Initialize database manager with specified path."""
        self.db_path = db_path
        self._ensure_db_directory()

    def _ensure_db_directory(self) -> None:
        """Ensure the database directory exists."""
        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)

    def get_connection(self) -> sqlite3.Connection:
        """Get a database connection with proper settings."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable dict-like row access
        conn.execute("PRAGMA foreign_keys = ON")  # Enable foreign key constraints
        return conn

    def initialize_database(self) -> None:
        """Create all necessary database tables."""
        with self.get_connection() as conn:
            # Create Images table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS images (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL UNIQUE,
                    filepath TEXT NOT NULL,
                    file_size INTEGER NOT NULL,
                    mime_type TEXT NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    upload_timestamp TEXT NOT NULL,
                    model_used TEXT NOT NULL,
                    embedding_vector BLOB,
                    embedding_dimension INTEGER,
                    thumbnail_path TEXT,
                    tags TEXT,  -- JSON array
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create SearchQueries table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS search_queries (
                    id TEXT PRIMARY KEY,
                    query_image_id TEXT NOT NULL,
                    model_used TEXT NOT NULL,
                    similarity_threshold REAL NOT NULL,
                    max_results INTEGER NOT NULL,
                    search_timestamp TEXT NOT NULL,
                    execution_time_ms INTEGER,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (query_image_id) REFERENCES images (id) ON DELETE CASCADE
                )
            """)

            # Create SearchResults table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS search_results (
                    id TEXT PRIMARY KEY,
                    query_id TEXT NOT NULL,
                    result_image_id TEXT NOT NULL,
                    similarity_score REAL NOT NULL,
                    rank INTEGER NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (query_id) REFERENCES search_queries (id) ON DELETE CASCADE,
                    FOREIGN KEY (result_image_id) REFERENCES images (id) ON DELETE CASCADE
                )
            """)

            # Create indexes for performance
            conn.execute("CREATE INDEX IF NOT EXISTS idx_images_filename ON images (filename)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_images_upload_timestamp ON images (upload_timestamp)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_images_model_used ON images (model_used)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_search_results_query_id ON search_results (query_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_search_results_score ON search_results (similarity_score)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_search_results_rank ON search_results (rank)")

            conn.commit()

    def get_images_count(self) -> int:
        """Get total count of images in the database."""
        with self.get_connection() as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM images")
            return cursor.fetchone()[0]

    def get_storage_info(self) -> Dict[str, Any]:
        """Get storage information for health checks."""
        with self.get_connection() as conn:
            # Get total images
            cursor = conn.execute("SELECT COUNT(*) FROM images")
            total_images = cursor.fetchone()[0]

            # Get total storage (this is approximate - we could calculate from file sizes too)
            cursor = conn.execute("SELECT SUM(file_size) FROM images")
            total_bytes = cursor.fetchone()[0] or 0
            storage_mb = total_bytes / (1024 * 1024)

            return {
                "total_images": total_images,
                "storage_used_mb": round(storage_mb, 2)
            }


# Global database manager instance
_db_manager: Optional[DatabaseManager] = None


def get_db_manager() -> DatabaseManager:
    """Get the global database manager instance."""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
    return _db_manager


def initialize_database() -> None:
    """Initialize the database with all required tables."""
    db_manager = get_db_manager()
    db_manager.initialize_database()


def get_connection() -> sqlite3.Connection:
    """Get a database connection using the global manager."""
    return get_db_manager().get_connection()


# Utility functions for common operations
def generate_uuid() -> str:
    """Generate a UUID string for database records."""
    return str(uuid.uuid4())


def format_timestamp(dt: Optional[datetime] = None) -> str:
    """Format datetime as ISO 8601 string."""
    if dt is None:
        dt = datetime.utcnow()
    return dt.isoformat() + "Z"


def parse_timestamp(timestamp_str: str) -> datetime:
    """Parse ISO 8601 timestamp string to datetime."""
    # Handle 'Z' timezone indicator
    if timestamp_str.endswith('Z'):
        timestamp_str = timestamp_str[:-1] + '+00:00'
    return datetime.fromisoformat(timestamp_str)