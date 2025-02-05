"""
LinkedIn browser automation module.

This module provides Playwright-based automation for sending LinkedIn
connection requests.
"""
from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass

from playwright.async_api import async_playwright

from .config import AppConfig
from .sheets import SheetClient


@dataclass
class ProfileCheck:
    connections_text: str
    has_current_role: bool


class RunAbortedError(Exception):
    pass


async def check_profile(page, config: AppConfig) -> ProfileCheck:
    """Check profile quality metrics."""
    raise NotImplementedError


def send_connections(
    config: AppConfig, sheet: SheetClient, limit: int, dry_run: bool = False
) -> None:
    """Send connection requests to planned profiles."""
    raise NotImplementedError
