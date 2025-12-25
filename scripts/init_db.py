#!/usr/bin/env python3
"""
Database initialization script for Image Library Management and Retrieval.

This script sets up the SQLite database with required tables,
indexes, and initial data for the image library system.
"""

import sys
from pathlib import Path
import argparse

# Add app directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "app"))

from utils.database import initialize_database, get_db_manager
from utils.logging import get_logger, setup_logging
from utils.config import get_config

logger = get_logger(__name__)


def create_directories(config) -> None:
    """Create necessary directories for the application."""
    directories = [
        config.image_storage_path,
        config.thumbnail_path,
        "models",
        "config",
        "logs",
        "app/tests",
    ]

    for directory in directories:
        dir_path = Path(directory)
        dir_path.mkdir(parents=True, exist_ok=True)
        logger.info(f"Created directory: {dir_path}")


def create_sample_data(db_manager, config) -> None:
    """Create sample data for testing (optional)."""
    logger.info("Skipping sample data creation (empty database ready)")


def verify_database_setup(db_manager) -> bool:
    """Verify that database was set up correctly."""
    try:
        with db_manager.get_connection() as conn:
            # Check if all tables exist
            cursor = conn.execute("""
                SELECT name FROM sqlite_master
                WHERE type='table' AND name IN ('images', 'search_queries', 'search_results')
            """)
            tables = [row[0] for row in cursor.fetchall()]

            expected_tables = ['images', 'search_queries', 'search_results']
            missing_tables = set(expected_tables) - set(tables)

            if missing_tables:
                logger.error(f"Missing tables: {missing_tables}")
                return False

            # Check if indexes exist
            cursor = conn.execute("""
                SELECT name FROM sqlite_master
                WHERE type='index' AND name LIKE 'idx_%'
            """)
            indexes = [row[0] for row in cursor.fetchall()]

            expected_indexes = [
                'idx_images_filename', 'idx_images_upload_timestamp',
                'idx_images_model_used', 'idx_search_results_query_id',
                'idx_search_results_score', 'idx_search_results_rank'
            ]
            missing_indexes = set(expected_indexes) - set(indexes)

            if missing_indexes:
                logger.warning(f"Missing indexes: {missing_indexes}")
                # Not critical for basic functionality

            logger.info("Database setup verification successful")
            return True

    except Exception as e:
        logger.error(f"Database verification failed: {e}")
        return False


def main() -> None:
    """Main function for database initialization."""
    parser = argparse.ArgumentParser(description="Initialize database for image retrieval app")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset existing database (WARNING: This will delete all data)"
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
    setup_logging(level=level, console_output=True)

    try:
        logger.info("Starting database initialization...")

        # Load configuration
        config = get_config()

        # Create directories
        create_directories(config)

        # Reset database if requested
        if args.reset:
            db_path = Path("data/database.db")
            if db_path.exists():
                logger.warning("Removing existing database...")
                db_path.unlink()
                logger.info("Existing database removed")

        # Initialize database
        logger.info("Initializing database schema...")
        initialize_database()

        # Get database manager for verification
        db_manager = get_db_manager()

        # Verify setup
        if verify_database_setup(db_manager):
            logger.info("Database initialization completed successfully")

            # Print database info
            storage_info = db_manager.get_storage_info()
            print(f"\nDatabase initialized successfully!")
            print(f"Database path: {db_manager.db_path}")
            print(f"Images: {storage_info['total_images']}")
            print(f"Storage used: {storage_info['storage_used_mb']} MB")

            # Print directory structure
            print(f"\nDirectories created:")
            print(f"  Images: {config.image_storage_path}")
            print(f"  Thumbnails: {config.thumbnail_path}")
            print(f"  Models: models/")
            print(f"  Logs: logs/")
            print(f"  Config: config/")

        else:
            logger.error("Database initialization failed")
            sys.exit(1)

    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()