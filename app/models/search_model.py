"""
Search models for Image Library Management and Retrieval.

This module provides SearchQuery and SearchResult entities with validation,
database operations, and business logic for similarity search operations.
"""

import uuid
import json
from datetime import datetime
from typing import Dict, List, Optional, Any, Union
from pathlib import Path

from utils.database import get_connection, generate_uuid, format_timestamp
from utils.config import get_config
from utils.logging import get_logger, handle_exceptions, log_performance, ImageRetrievalError, ValidationError, DatabaseError

logger = get_logger(__name__)


class SearchQuery:
    """Model representing a similarity search request."""

    def __init__(self, id: str = None, query_image_id: str = None, model: str = None,
                 similarity_threshold: float = None, max_results: int = None,
                 search_timestamp: str = None, execution_time_ms: float = None):
        """
        Initialize SearchQuery model with provided data.

        Args:
            id: Unique identifier for the search query
            query_image_id: Reference to Image used as query
            model: CV model used for comparison (vit, resnet)
            similarity_threshold: Minimum similarity score (0.0-1.0)
            max_results: Maximum number of results to return
            search_timestamp: ISO 8601 datetime of search
            execution_time_ms: Search execution time in milliseconds
        """
        self.id = id or str(generate_uuid())
        self.query_image_id = query_image_id
        self.model = model or "vit"
        self.similarity_threshold = similarity_threshold if similarity_threshold is not None else 0.7
        self.max_results = max_results if max_results is not None else 20
        self.search_timestamp = search_timestamp or format_timestamp()
        self.execution_time_ms = execution_time_ms

    def validate(self) -> None:
        """
        Validate search query data against business rules.

        Raises:
            ValidationError: If validation fails
        """
        if not self.query_image_id:
            raise ValidationError("Query image ID is required", "query_image_id")

        if not self.model or self.model not in ["vit", "resnet", "osnet"]:
            raise ValidationError(
                f"Invalid model: {self.model}. Must be 'vit', 'resnet' or 'osnet'",
                "model",
                self.model
            )

        if self.similarity_threshold is not None:
            if not 0.0 <= self.similarity_threshold <= 1.0:
                raise ValidationError(
                    "Similarity threshold must be between 0.0 and 1.0",
                    "similarity_threshold",
                    self.similarity_threshold
                )

        if self.max_results is not None:
            if not 1 <= self.max_results <= 100:
                raise ValidationError(
                    "Max results must be between 1 and 100",
                    "max_results",
                    self.max_results
                )

    def to_dict(self) -> Dict[str, Any]:
        """Convert model to dictionary representation."""
        return {
            'id': self.id,
            'query_image_id': self.query_image_id,
            'model': self.model,
            'similarity_threshold': self.similarity_threshold,
            'max_results': self.max_results,
            'search_timestamp': self.search_timestamp,
            'execution_time_ms': self.execution_time_ms
        }

    def to_api_response(self) -> Dict[str, Any]:
        """Convert model to API response format."""
        return self.to_dict()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SearchQuery':
        """Create SearchQuery model from dictionary."""
        return cls(
            id=data.get('id'),
            query_image_id=data.get('query_image_id'),
            model=data.get('model'),
            similarity_threshold=data.get('similarity_threshold'),
            max_results=data.get('max_results'),
            search_timestamp=data.get('search_timestamp'),
            execution_time_ms=data.get('execution_time_ms')
        )

    @classmethod
    def from_database_row(cls, row) -> 'SearchQuery':
        """Create SearchQuery model from database row."""
        return cls(
            id=row['id'],
            query_image_id=row['query_image_id'],
            model=row['model_used'],
            similarity_threshold=row['similarity_threshold'],
            max_results=row['max_results'],
            search_timestamp=row['search_timestamp'],
            execution_time_ms=row['execution_time_ms']
        )


class SearchResult:
    """Model representing a single similarity search result."""

    def __init__(self, id: str = None, query_id: str = None, result_image_id: str = None,
                 similarity_score: float = None, rank: int = None):
        """
        Initialize SearchResult model with provided data.

        Args:
            id: Unique identifier for the search result
            query_id: Reference to SearchQuery
            result_image_id: Reference to Image
            similarity_score: Cosine similarity score (0.0-1.0)
            rank: Position in results (1-based)
        """
        self.id = id or str(generate_uuid())
        self.query_id = query_id
        self.result_image_id = result_image_id
        self.similarity_score = similarity_score
        self.rank = rank

    def validate(self) -> None:
        """
        Validate search result data against business rules.

        Raises:
            ValidationError: If validation fails
        """
        if not self.query_id:
            raise ValidationError("Query ID is required", "query_id")

        if not self.result_image_id:
            raise ValidationError("Result image ID is required", "result_image_id")

        if self.similarity_score is not None:
            if not 0.0 <= self.similarity_score <= 1.0:
                raise ValidationError(
                    "Similarity score must be between 0.0 and 1.0",
                    "similarity_score",
                    self.similarity_score
                )

        if self.rank is not None:
            if not isinstance(self.rank, int) or self.rank < 1:
                raise ValidationError(
                    "Rank must be a positive integer",
                    "rank",
                    self.rank
                )

    def to_dict(self) -> Dict[str, Any]:
        """Convert model to dictionary representation."""
        return {
            'id': self.id,
            'query_id': self.query_id,
            'result_image_id': self.result_image_id,
            'similarity_score': self.similarity_score,
            'rank': self.rank
        }

    def to_api_response(self, image_model=None) -> Dict[str, Any]:
        """
        Convert model to API response format.

        Args:
            image_model: Optional Image model to include additional fields

        Returns:
            Dictionary representation for API response
        """
        response = {
            'result_image_id': self.result_image_id,
            'similarity_score': self.similarity_score,
            'rank': self.rank
        }

        if image_model:
            response.update({
                'thumbnail_url': image_model.thumbnail_path,
                'filename': image_model.filename
            })

        return response

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SearchResult':
        """Create SearchResult model from dictionary."""
        return cls(
            id=data.get('id'),
            query_id=data.get('query_id'),
            result_image_id=data.get('result_image_id'),
            similarity_score=data.get('similarity_score'),
            rank=data.get('rank')
        )

    @classmethod
    def from_database_row(cls, row) -> 'SearchResult':
        """Create SearchResult model from database row."""
        return cls(
            id=row['id'],
            query_id=row['query_id'],
            result_image_id=row['result_image_id'],
            similarity_score=row['similarity_score'],
            rank=row['rank']
        )


class SearchRepository:
    """Repository for SearchQuery and SearchResult database operations."""

    def __init__(self):
        """Initialize repository."""
        self.config = get_config()

    @handle_exceptions(logger)
    @log_performance("save_search_query")
    def save_search_query(self, query: SearchQuery) -> SearchQuery:
        """
        Save search query to database.

        Args:
            query: SearchQuery object to save

        Returns:
            Saved SearchQuery object

        Raises:
            DatabaseError: If save fails
        """
        query.validate()

        with get_connection() as conn:
            try:
                cursor = conn.execute("""
                    INSERT INTO search_queries (
                        id, query_image_id, model_used, similarity_threshold, max_results,
                        search_timestamp, execution_time_ms, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    query.id, query.query_image_id, query.model,
                    query.similarity_threshold, query.max_results,
                    query.search_timestamp, query.execution_time_ms,
                    format_timestamp()
                ))

                conn.commit()
                logger.info(f"Search query saved: {query.id}")
                return query

            except Exception as e:
                conn.rollback()
                logger.error(f"Failed to save search query {query.id}: {e}")
                raise DatabaseError(f"Failed to save search query: {e}", table="search_queries")

    @handle_exceptions(logger)
    @log_performance("save_search_results")
    def save_search_results(self, query_id: str, results: List[SearchResult]) -> List[SearchResult]:
        """
        Save multiple search results to database.

        Args:
            query_id: ID of associated SearchQuery
            results: List of SearchResult objects

        Returns:
            List of saved SearchResult objects

        Raises:
            DatabaseError: If save fails
        """
        if not results:
            return []

        # Validate all results
        for result in results:
            result.validate()
            result.query_id = query_id  # Ensure query_id is set

        with get_connection() as conn:
            try:
                # Batch insert for efficiency
                conn.executemany("""
                    INSERT INTO search_results (
                        id, query_id, result_image_id, similarity_score, rank, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """, [
                    (
                        result.id, result.query_id, result.result_image_id,
                        result.similarity_score, result.rank, format_timestamp()
                    )
                    for result in results
                ])

                conn.commit()
                logger.info(f"Search results saved for query {query_id}: {len(results)} results")
                return results

            except Exception as e:
                conn.rollback()
                logger.error(f"Failed to save search results for {query_id}: {e}")
                raise DatabaseError(f"Failed to save search results: {e}", table="search_results")

    @handle_exceptions(logger)
    @log_performance("find_search_query_by_id")
    def find_search_query_by_id(self, query_id: str) -> Optional[SearchQuery]:
        """
        Find search query by ID.

        Args:
            query_id: ID to search for

        Returns:
            SearchQuery object if found, None otherwise
        """
        with get_connection() as conn:
            cursor = conn.execute("""
                SELECT * FROM search_queries WHERE id = ?
            """, (query_id,))

            row = cursor.fetchone()
            if row:
                return SearchQuery.from_database_row(row)
            return None

    @handle_exceptions(logger)
    @log_performance("find_results_by_query_id")
    def find_results_by_query_id(self, query_id: str) -> List[SearchResult]:
        """
        Find all results for a search query.

        Args:
            query_id: ID of SearchQuery

        Returns:
            List of SearchResult objects sorted by rank
        """
        with get_connection() as conn:
            cursor = conn.execute("""
                SELECT * FROM search_results
                WHERE query_id = ?
                ORDER BY rank ASC
            """, (query_id,))

            rows = cursor.fetchall()
            return [SearchResult.from_database_row(row) for row in rows]

    @handle_exceptions(logger)
    @log_performance("find_results_with_images")
    def find_results_with_images(self, query_id: str) -> List[Dict[str, Any]]:
        """
        Find search results with associated image metadata.

        Args:
            query_id: ID of SearchQuery

        Returns:
            List of result dictionaries with image data
        """
        with get_connection() as conn:
            cursor = conn.execute("""
                SELECT
                    sr.id as result_id,
                    sr.result_image_id,
                    sr.similarity_score,
                    sr.rank,
                    i.filename,
                    i.thumbnail_path,
                    i.file_size,
                    i.mime_type,
                    i.width,
                    i.height
                FROM search_results sr
                JOIN images i ON sr.result_image_id = i.id
                WHERE sr.query_id = ?
                ORDER BY sr.rank ASC
            """, (query_id,))

            rows = cursor.fetchall()
            return [
                {
                    'result_id': row['result_id'],
                    'result_image_id': row['result_image_id'],
                    'similarity_score': row['similarity_score'],
                    'rank': row['rank'],
                    'filename': row['filename'],
                    'thumbnail_url': row['thumbnail_path'],
                    'file_size': row['file_size'],
                    'mime_type': row['mime_type'],
                    'width': row['width'],
                    'height': row['height']
                }
                for row in rows
            ]

    @handle_exceptions(logger)
    @log_performance("delete_search_results_by_query_id")
    def delete_search_results_by_query_id(self, query_id: str) -> bool:
        """
        Delete all search results for a query.

        Args:
            query_id: ID of SearchQuery

        Returns:
            True if results were deleted, False otherwise
        """
        with get_connection() as conn:
            try:
                cursor = conn.execute("""
                    DELETE FROM search_results WHERE query_id = ?
                """, (query_id,))

                affected_rows = cursor.rowcount
                conn.commit()

                if affected_rows > 0:
                    logger.info(f"Deleted {affected_rows} search results for query {query_id}")
                    return True

                return False

            except Exception as e:
                conn.rollback()
                logger.error(f"Failed to delete search results for {query_id}: {e}")
                raise DatabaseError(f"Failed to delete search results: {e}", table="search_results")

    @handle_exceptions(logger)
    @log_performance("get_search_statistics")
    def get_search_statistics(self) -> Dict[str, Any]:
        """
        Get search operation statistics.

        Returns:
            Dictionary with search statistics
        """
        with get_connection() as conn:
            # Total searches
            cursor = conn.execute("SELECT COUNT(*) FROM search_queries")
            total_searches = cursor.fetchone()[0]

            # Average execution time
            cursor = conn.execute("""
                SELECT AVG(execution_time_ms) FROM search_queries
                WHERE execution_time_ms IS NOT NULL
            """)
            avg_execution_time = cursor.fetchone()[0] or 0

            # Searches by model
            cursor = conn.execute("""
                SELECT model, COUNT(*)
                FROM search_queries
                GROUP BY model
            """)
            model_counts = {row[0]: row[1] for row in cursor.fetchall()}

            # Average results per search
            cursor = conn.execute("""
                SELECT AVG(result_count)
                FROM (
                    SELECT query_id, COUNT(*) as result_count
                    FROM search_results
                    GROUP BY query_id
                )
            """)
            avg_results_per_search = cursor.fetchone()[0] or 0

            return {
                'total_searches': total_searches,
                'avg_execution_time_ms': round(avg_execution_time, 2),
                'model_counts': model_counts,
                'avg_results_per_search': round(avg_results_per_search, 2)
            }
