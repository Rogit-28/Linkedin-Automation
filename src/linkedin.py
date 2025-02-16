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
    """Check if profile has a current role. Scrolls to experience section."""
    logging.debug("Checking for current role...")
    
    selectors = ["div#experience", "section#experience"]
    for selector in selectors:
        locator = page.locator(selector)
        if await locator.count() > 0:
            # Scroll to experience section
            await locator.first.scroll_into_view_if_needed()
            await asyncio.sleep(1)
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
    """
    Check profile quality metrics.
    Flow: get connections -> scroll to experience -> scroll back to top
    """
    # Get connections (should be visible near top)
    connections_text = await _find_connections_text(page)
    
    # Check current role (scrolls down to experience)
    has_current_role = await _has_current_role(page) if config.filters.require_current_role else True
    
    # IMPORTANT: Scroll back to top so Connect button search finds the right one
    await page.evaluate("window.scrollTo(0, 0)")
    await asyncio.sleep(1)
    
    return ProfileCheck(connections_text=connections_text, has_current_role=has_current_role)


async def _send_connection_request(page, config: AppConfig, name: str, note: str, stop_at_note: bool = False) -> bool:
    """
    Send a connection request on the current profile page.
    Assumes page is already scrolled to top (done by check_profile).
    
    Two flows:
    1. Direct Connect button visible in profile header
    2. Connect option inside "More" dropdown menu
    
    Returns True if successful, False otherwise.
    """
    logging.info("Attempting to send connection request to %s", name)
    
    connect_btn = None
    
    # Flow 1: Direct Connect button in profile header area
    connect_selectors = [
        'div.ph5 button:has-text("Connect")',
        'main section button:has-text("Connect")',
    ]
    
    for selector in connect_selectors:
        try:
            locator = page.locator(selector).first
            if await locator.count() > 0 and await locator.is_visible():
                connect_btn = locator
                logging.info("Found direct Connect button: %s", selector)
                break
        except Exception:
            continue
    
    # Flow 2: Connect inside "More" dropdown
    if not connect_btn:
        logging.info("No direct Connect button, trying More dropdown...")
        more_btn = page.locator('div.ph5 button:has-text("More")').first
        
        if await more_btn.count() > 0 and await more_btn.is_visible():
            await _highlight_and_click(more_btn, "More dropdown")
            await asyncio.sleep(1.5)
            
            # Look for Connect in the open dropdown
            dropdown_connect_selectors = [
                '.artdeco-dropdown__content--is-open div:has-text("Connect")',
                '.artdeco-dropdown__content--is-open li:has-text("Connect")',
            ]
            
            for selector in dropdown_connect_selectors:
                locator = page.locator(selector).first
                if await locator.count() > 0 and await locator.is_visible():
                    connect_btn = locator
                    logging.info("Found Connect in dropdown: %s", selector)
                    break
            
            if not connect_btn:
                logging.warning("Connect not found in More dropdown")
                return False
        else:
            logging.warning("Neither Connect button nor More dropdown found")
            return False
    
    await _highlight_and_click(connect_btn, "Connect")
    await asyncio.sleep(2)
    
    # Look for "Add a note" button in the modal
    add_note_btn = page.locator('button:has-text("Add a note")').first
    if await add_note_btn.count() > 0:
        await _highlight_and_click(add_note_btn, "Add a note")
        await asyncio.sleep(1)
    
    # Find the note textarea and fill it
    note_textarea = page.locator('textarea[name="message"], textarea#custom-message').first
    if await note_textarea.count() > 0:
        await note_textarea.fill(note)
        logging.info("Filled note: %s...", note[:50])
        await asyncio.sleep(1)
    else:
        logging.warning("Note textarea not found")
    
    if stop_at_note:
        logging.info("--stop-at-note: Stopping before sending")
        return False
    
    # Click Send button
    send_btn = page.locator('button:has-text("Send")').first
    if await send_btn.count() > 0:
        await _highlight_and_click(send_btn, "Send")
        await asyncio.sleep(2)
        logging.info("Connection request sent to %s", name)
        return True
    else:
        logging.warning("Send button not found")
        return False


async def _send_connections_async(
    config: AppConfig, sheet: SheetClient, limit: int, dry_run: bool = False, stop_at_note: bool = False, target_row: int | None = None
) -> None:
    """Async implementation of send_connections."""
    logging.info("Starting send run (limit=%s, dry_run=%s, target_row=%s)", limit, dry_run, target_row)
    run_id = uuid.uuid4().hex[:8]
    
    week_start = datetime.now(timezone.utc) - timedelta(days=7)
    already_sent = sheet.count_sent_since(week_start)
    remaining = max(config.limits.weekly_cap - already_sent, 0)
    logging.info("Weekly stats: sent=%s, remaining=%s", already_sent, remaining)
    
    if remaining <= 0 and not target_row:
        logging.info("Weekly cap reached.")
        return
    
    # Fetch rows to process
    if target_row:
        row = sheet.fetch_row_by_index(target_row)
        if not row:
            logging.error("Row %d not found", target_row)
            return
        planned_rows = [row]
        logging.info("Targeting specific row %d: %s", target_row, row.payload.get("Name", "Unknown"))
    else:
        planned_rows = sheet.fetch_planned(min(limit, remaining))
        if not planned_rows:
            logging.info("No planned rows found.")
            return
    
    logging.info("Fetched %d rows to process", len(planned_rows))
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
            
            logging.info("[%d/%d] Processing: %s (row %d)", idx + 1, len(planned_rows), name, row.row_index)
            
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
            
            # Skip filter checks if targeting specific row
            if not target_row:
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
            
            # Render the note
            note, note_error = render_note(config, row.payload)
            if note_error:
                logging.warning("Note error for %s: %s", name, note_error)
                sheet.mark_error(url, ERROR_TAG_UNKNOWN, f"Note error: {note_error}", check.connections_text)
                await _sleep_between()
                continue
            
            # Send the connection request
            success = await _send_connection_request(page, config, name, note, stop_at_note)
            
            if success:
                sheet.mark_sent(url, note, check.connections_text)
            elif not stop_at_note:
                sheet.mark_error(url, ERROR_TAG_UNKNOWN, "Failed to send request", check.connections_text)
            
            await _sleep_between()
        
        await context.close()


def send_connections(
    config: AppConfig, sheet: SheetClient, limit: int, dry_run: bool = False, stop_at_note: bool = False, target_row: int | None = None
) -> None:
    """Send connection requests to planned profiles."""
    asyncio.run(_send_connections_async(config, sheet, limit, dry_run, stop_at_note, target_row))
