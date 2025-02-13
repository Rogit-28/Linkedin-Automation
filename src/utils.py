"""
Utility functions module.

This module provides common utility functions used across the application.
"""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .config import AppConfig


def ensure_directories(config: AppConfig) -> None:
    """Create required directories if they don't exist."""
    config.paths.logs_dir.mkdir(parents=True, exist_ok=True)
    config.paths.exports_dir.mkdir(parents=True, exist_ok=True)


def setup_logging(config: AppConfig) -> None:
    """Configure logging with rotating file handler."""
    log_file = config.paths.logs_dir / "linkedin_automation.log"
    
    # Rotating file handler - 10MB max, keep 3 backups
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=10 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            file_handler,
            logging.StreamHandler(),
        ],
    )
