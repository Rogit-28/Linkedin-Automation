"""
Utility functions module.

This module provides common utility functions used across the application.
"""
from __future__ import annotations

import logging
from pathlib import Path

from .config import AppConfig


def ensure_directories(config: AppConfig) -> None:
    """Create required directories if they don't exist."""
    config.paths.logs_dir.mkdir(parents=True, exist_ok=True)
    config.paths.exports_dir.mkdir(parents=True, exist_ok=True)


def setup_logging(config: AppConfig) -> None:
    """Configure logging with file and console output."""
    log_file = config.paths.logs_dir / "linkedin_automation.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(),
        ],
    )
