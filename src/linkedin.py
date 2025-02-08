"""
LinkedIn browser automation module.

This module provides Playwright-based automation for sending LinkedIn
connection requests.
"""
from __future__ import annotations

import asyncio
import logging
import random
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import async_playwright

from .config import AppConfig
from .sheets import (
    ERROR_TAG_PAGE_NOT_FOUND,
    ERROR_TAG_TIMEOUT,
    SheetClient,
)


@dataclass
class ProfileCheck:
    connections_text: str
    has_current_role: bool


class RunAbortedError(Exception):
    pass


_CONNECTION_RE = re.compile(r"(\d+\+?)")
_CONSECUTIVE_ERROR_LIMIT = 3


def _parse_connections(text: str) -> int | None:
    """Parse connection count from text."""
    if not text:
        return None
    match = _CONNECTION_RE.search(text.replace(",", ""))
    if not match:
        return None
    value = match.group(1)
    if value.endswith("+"):
        value = value[:-1]
    try:
        return int(value)
    except ValueError:
        return None


async def _find_connections_text(page) -> str:
    """Find connections text on profile page."""
    logging.debug("Looking for connections text...")
    
    # Try text-based selector first
    try:
        locator = page.locator('span:has-text("connections")')
        count = await locator.count()
        if count > 0:
            text = await locator.first.inner_text()
            return text.strip()
    except Exception:
        pass
    
    return ""


async def _has_current_role(page) -> bool:
    """Check if profile has a current role."""
    logging.debug("Checking for current role...")
    
    selectors = ["div#experience", "section#experience"]
    for selector in selectors:
        locator = page.locator(selector)
        if await locator.count() > 0:
            text = await locator.first.inner_text()
            if "present" in text.lower() or "current" in text.lower():
                return True
    
    return False


async def _is_page_not_found(page) -> bool:
    """Check if profile page shows not found error."""
    not_found_patterns = [
        "this page doesn't exist",
        "page not found",
        "this linkedin page isn't available",
    ]
    body_text = await page.locator("body").inner_text()
    body_text = body_text.lower()
    for pattern in not_found_patterns:
        if pattern in body_text:
            return True
    return False


async def _sleep_between() -> None:
    """Random delay between actions."""
    delay = random.uniform(3, 8)
    logging.debug("Sleeping for %.2f seconds...", delay)
    await asyncio.sleep(delay)


async def check_profile(page, config: AppConfig) -> ProfileCheck:
    """Check profile quality metrics."""
    connections_text = await _find_connections_text(page)
    has_current_role = await _has_current_role(page) if config.filters.require_current_role else True
    return ProfileCheck(connections_text=connections_text, has_current_role=has_current_role)


async def _send_connections_async(
    config: AppConfig, sheet: SheetClient, limit: int, dry_run: bool = False
) -> None:
    """Async implementation of send_connections."""
    logging.info("Starting send run (limit=%s, dry_run=%s)", limit, dry_run)
    run_id = uuid.uuid4().hex[:8]
    
    week_start = datetime.now(timezone.utc) - timedelta(days=7)
    already_sent = sheet.count_sent_since(week_start)
    remaining = max(config.limits.weekly_cap - already_sent, 0)
    logging.info("Weekly stats: sent=%s, remaining=%s", already_sent, remaining)
    
    if remaining <= 0:
        logging.info("Weekly cap reached.")
        return
    
    planned_rows = sheet.fetch_planned(min(limit, remaining))
    if not planned_rows:
        logging.info("No planned rows found.")
        return
    
    # TODO: Implement browser launch and profile processing
    raise NotImplementedError


def send_connections(
    config: AppConfig, sheet: SheetClient, limit: int, dry_run: bool = False
) -> None:
    """Send connection requests to planned profiles."""
    asyncio.run(_send_connections_async(config, sheet, limit, dry_run))
