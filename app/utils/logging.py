"""
Logging configuration and error handling for Image Library Management and Retrieval.

This module provides centralized logging setup with structured logging
and error handling utilities for consistent error reporting.
"""

import logging
import logging.handlers
import traceback
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any
from functools import wraps
import json


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else None,
                "message": str(record.exc_info[1]) if record.exc_info[1] else None,
                "traceback": traceback.format_exception(*record.exc_info) if record.exc_info else None,
            }

        # Add extra fields if present
        for key, value in record.__dict__.items():
            if key not in ["name", "msg", "args", "levelname", "levelno", "pathname",
                          "filename", "module", "lineno", "funcName", "created",
                          "msecs", "relativeCreated", "thread", "threadName",
                          "processName", "process", "getMessage", "exc_info", "exc_text", "stack_info"]:
                log_entry[key] = value

        return json.dumps(log_entry)


class ImageRetrievalError(Exception):
    """Base exception for image retrieval application."""

    def __init__(self, message: str, error_code: str = None, details: Dict[str, Any] = None):
        super().__init__(message)
        self.error_code = error_code or "UNKNOWN_ERROR"
        self.details = details or {}
        self.timestamp = datetime.utcnow().isoformat() + "Z"

    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to dictionary for API responses."""
        return {
            "error": {
                "code": self.error_code,
                "message": str(self),
                "timestamp": self.timestamp,
                "details": self.details
            }
        }


class ValidationError(ImageRetrievalError):
    """Raised when input validation fails."""

    def __init__(self, message: str, field: str = None, value: Any = None):
        details = {}
        if field:
            details["field"] = field
        if value is not None:
            details["invalid_value"] = str(value)
        super().__init__(message, "VALIDATION_ERROR", details)


class StorageError(ImageRetrievalError):
    """Raised when file storage operations fail."""

    def __init__(self, message: str, file_path: str = None, operation: str = None):
        details = {}
        if file_path:
            details["file_path"] = file_path
        if operation:
            details["operation"] = operation
        super().__init__(message, "STORAGE_ERROR", details)


class ModelError(ImageRetrievalError):
    """Raised when ML model operations fail."""

    def __init__(self, message: str, model_name: str = None, operation: str = None, original_error: Exception = None):
        details = {}
        if model_name:
            details["model_name"] = model_name
        if operation:
            details["operation"] = operation
        if original_error:
            details["original_error"] = str(original_error)
        super().__init__(message, "MODEL_ERROR", details)


class DatabaseError(ImageRetrievalError):
    """Raised when database operations fail."""

    def __init__(self, message: str, query: str = None, table: str = None):
        details = {}
        if query:
            details["query"] = query
        if table:
            details["table"] = table
        super().__init__(message, "DATABASE_ERROR", details)


class SearchError(ImageRetrievalError):
    """Raised when search operations fail."""

    def __init__(self, message: str, query_image_id: str = None, model: str = None):
        details = {}
        if query_image_id:
            details["query_image_id"] = query_image_id
        if model:
            details["model"] = model
        super().__init__(message, "SEARCH_ERROR", details)


def setup_logging(
    level: str = "INFO",
    log_file: Optional[str] = None,
    json_format: bool = True,
    console_output: bool = True
) -> None:
    """Setup application logging configuration."""
    # Create logs directory if needed
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

    # Set up root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper()))

    # Clear existing handlers
    root_logger.handlers.clear()

    # Choose formatter
    formatter = JSONFormatter() if json_format else logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Console handler
    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)

    # File handler with rotation
    if log_file:
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5
        )
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance with the specified name."""
    return logging.getLogger(name)


def handle_exceptions(logger: Optional[logging.Logger] = None, reraise: bool = True):
    """Decorator to handle exceptions and log them consistently."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            func_logger = logger or logging.getLogger(func.__module__)
            try:
                return func(*args, **kwargs)
            except ImageRetrievalError:
                # Re-raise our custom exceptions
                func_logger.error(
                    f"Application error in {func.__name__}: {str(sys.exc_info()[1])}",
                    exc_info=True
                )
                if reraise:
                    raise
                return None
            except Exception as e:
                # Wrap unexpected exceptions
                error = ImageRetrievalError(
                    f"Unexpected error in {func.__name__}: {str(e)}",
                    "UNEXPECTED_ERROR",
                    {"original_exception": str(e), "function": func.__name__}
                )
                func_logger.error(
                    f"Unexpected error in {func.__name__}: {str(e)}",
                    exc_info=True
                )
                if reraise:
                    raise error
                return None
        return wrapper
    return decorator


def log_performance(operation_name: str):
    """Decorator to log function performance."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            logger = logging.getLogger(func.__module__)
            start_time = datetime.utcnow()
            try:
                result = func(*args, **kwargs)
                end_time = datetime.utcnow()
                duration_ms = (end_time - start_time).total_seconds() * 1000

                logger.info(
                    f"Performance: {operation_name} completed",
                    extra={
                        "operation": operation_name,
                        "duration_ms": duration_ms,
                        "success": True,
                        "function": func.__name__
                    }
                )
                return result
            except Exception as e:
                end_time = datetime.utcnow()
                duration_ms = (end_time - start_time).total_seconds() * 1000

                logger.error(
                    f"Performance: {operation_name} failed",
                    extra={
                        "operation": operation_name,
                        "duration_ms": duration_ms,
                        "success": False,
                        "function": func.__name__,
                        "error": str(e)
                    }
                )
                raise
        return wrapper
    return decorator


# Context manager for database operations
class DatabaseLogger:
    """Context manager to log database operations."""

    def __init__(self, operation: str, table: str = None, logger: logging.Logger = None):
        self.operation = operation
        self.table = table
        self.logger = logger or logging.getLogger(__name__)
        self.start_time = None

    def __enter__(self):
        self.start_time = datetime.utcnow()
        self.logger.debug(f"Database operation started: {self.operation}", extra={
            "operation": self.operation,
            "table": self.table,
            "start_time": self.start_time.isoformat() + "Z"
        })
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        end_time = datetime.utcnow()
        duration_ms = (end_time - self.start_time).total_seconds() * 1000

        if exc_type:
            self.logger.error(f"Database operation failed: {self.operation}", extra={
                "operation": self.operation,
                "table": self.table,
                "duration_ms": duration_ms,
                "success": False,
                "error": str(exc_val)
            })
        else:
            self.logger.debug(f"Database operation completed: {self.operation}", extra={
                "operation": self.operation,
                "table": self.table,
                "duration_ms": duration_ms,
                "success": True
            })
        return False  # Don't suppress exceptions


def initialize_logging(config) -> None:
    """Initialize logging based on configuration."""
    setup_logging(
        level=config.get("LOG_LEVEL", "INFO"),
        log_file=config.get("LOG_FILE", "logs/app.log"),
        json_format=config.get("LOG_JSON_FORMAT", True),
        console_output=config.get("LOG_CONSOLE", True)
    )