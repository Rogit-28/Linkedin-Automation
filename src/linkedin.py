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
    ERROR_TAG_UNKNOWN,
    SheetClient,
)
from .templates import render_note


# Visual debugging - highlights elements before clicking
DEBUG_VISUAL = True


@dataclass
class ProfileCheck:
    connections_text: str
    has_current_role: bool


class RunAbortedError(Exception):
    pass


_CONNECTION_RE = re.compile(r"(\d+\+?)")
_CONSECUTIVE_ERROR_LIMIT = 3


async def _highlight_and_click(element, label: str = ""):
    """Highlight an element with red border and click it."""
    if DEBUG_VISUAL:
        try:
            await element.evaluate("""el => {
                el.style.outline = '3px solid red';
                el.style.outlineOffset = '2px';
            }""")
        except Exception:
            pass
    
    logging.info(">>> CLICK: %s", label)
    await element.click()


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


async def _wait_for_captcha(page) -> None:
    """Wait if CAPTCHA is detected."""
    captcha_locator = page.locator("iframe[title*='captcha']")
    if await captcha_locator.count() == 0:
        return
    logging.warning("Captcha detected. Solve it to continue.")
    while await captcha_locator.count() > 0:
        await asyncio.sleep(5)
    logging.info("Captcha resolved, continuing...")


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
    config: AppConfig, sheet: SheetClient, limit: int, dry_run: bool = False, stop_at_note: bool = False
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
    
    logging.info("Fetched %d planned rows to process", len(planned_rows))
    consecutive_errors = 0
    
    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(config.chrome.user_data_dir),
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        
        page = context.pages[0] if context.pages else await context.new_page()
        
        for idx, row in enumerate(planned_rows):
            url = row.payload.get("Linkedin url")
            name = row.payload.get("Name", "Unknown")
            
            logging.info("[%d/%d] Processing: %s", idx + 1, len(planned_rows), name)
            
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                await asyncio.sleep(2)
                await _wait_for_captcha(page)
            except PlaywrightTimeoutError:
                logging.warning("Timeout loading %s", url)
                sheet.mark_error(url, ERROR_TAG_TIMEOUT, "Timeout loading profile")
                consecutive_errors += 1
                if consecutive_errors >= _CONSECUTIVE_ERROR_LIMIT:
                    logging.error("Aborting: %d consecutive errors", consecutive_errors)
                    break
                await _sleep_between()
                continue
            
            if await _is_page_not_found(page):
                sheet.mark_error(url, ERROR_TAG_PAGE_NOT_FOUND, "Profile not found")
                consecutive_errors += 1
                if consecutive_errors >= _CONSECUTIVE_ERROR_LIMIT:
                    logging.error("Aborting: %d consecutive errors", consecutive_errors)
                    break
                await _sleep_between()
                continue
            
            consecutive_errors = 0  # Reset on success
            
            check = await check_profile(page, config)
            connections_value = _parse_connections(check.connections_text) or 0
            
            if connections_value < config.filters.min_connections:
                sheet.mark_skipped(url, f"Low connections: {connections_value}", check.connections_text)
                await _sleep_between()
                continue
            
            if config.filters.require_current_role and not check.has_current_role:
                sheet.mark_skipped(url, "No current role", check.connections_text)
                await _sleep_between()
                continue
            
            if dry_run:
                logging.info("[DRY RUN] Would send to %s", name)
                await _sleep_between()
                continue
            
            # TODO: Implement actual connection sending
            raise NotImplementedError("Connection sending not yet implemented")
        
        await context.close()


def send_connections(
    config: AppConfig, sheet: SheetClient, limit: int, dry_run: bool = False, stop_at_note: bool = False
) -> None:
    """Send connection requests to planned profiles."""
    asyncio.run(_send_connections_async(config, sheet, limit, dry_run, stop_at_note))
