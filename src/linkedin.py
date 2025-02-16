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


DEBUG_VISUAL = True
CONSECUTIVE_ERROR_LIMIT = 3
CONNECTION_RE = re.compile(r"(\d+\+?)")


@dataclass
class ProfileCheck:
    connections_text: str
    has_current_role: bool


async def _highlight_and_click(element, label: str = "") -> None:
    """Highlight element and click it."""
    if DEBUG_VISUAL:
        try:
            await element.evaluate("el => { el.style.outline = '3px solid red'; }")
        except Exception:
            pass
    logging.info(">>> CLICK: %s", label)
    await element.click()


def _parse_connections(text: str) -> int | None:
    """Parse connection count from text like '500+ connections'."""
    if not text:
        return None
    match = CONNECTION_RE.search(text.replace(",", ""))
    if not match:
        return None
    value = match.group(1).rstrip("+")
    try:
        return int(value)
    except ValueError:
        return None


async def _find_connections_text(page) -> str:
    """Find connections text on profile page."""
    try:
        locator = page.locator('span:has-text("connections")')
        if await locator.count() > 0:
            return (await locator.first.inner_text()).strip()
    except Exception:
        pass
    return ""


async def _has_current_role(page) -> bool:
    """Check if profile has a current role (Present/Current in experience)."""
    for selector in ["div#experience", "section#experience"]:
        locator = page.locator(selector)
        if await locator.count() > 0:
            text = (await locator.first.inner_text()).lower()
            if "present" in text or "current" in text:
                return True
    return False


async def _is_page_not_found(page) -> bool:
    """Check if profile page shows not found error."""
    body_text = (await page.locator("body").inner_text()).lower()
    return any(p in body_text for p in [
        "this page doesn't exist",
        "page not found",
        "this linkedin page isn't available",
    ])


async def _wait_for_captcha(page) -> None:
    """Wait if CAPTCHA is detected."""
    captcha = page.locator("iframe[title*='captcha']")
    if await captcha.count() == 0:
        return
    logging.warning("Captcha detected. Solve it to continue.")
    while await captcha.count() > 0:
        await asyncio.sleep(5)
    logging.info("Captcha resolved, continuing...")


async def _sleep_between() -> None:
    """Random delay between actions (3-8 seconds)."""
    await asyncio.sleep(random.uniform(3, 8))


async def check_profile(page, config: AppConfig) -> ProfileCheck:
    """Check profile quality metrics."""
    connections_text = await _find_connections_text(page)
    has_current_role = await _has_current_role(page) if config.filters.require_current_role else True
    return ProfileCheck(connections_text=connections_text, has_current_role=has_current_role)


async def _send_connection_request(page, name: str, note: str, stop_at_note: bool = False) -> bool:
    """Send a connection request on the current profile page."""
    logging.info("Attempting to send connection request to %s", name)
    
    await page.evaluate("window.scrollTo(0, 0)")
    await asyncio.sleep(1)
    
    # Find visible Connect button
    connect_selectors = [
        'main button:has-text("Connect")',
        'section.artdeco-card button:has-text("Connect")',
        'div.ph5 button:has-text("Connect")',
    ]
    
    connect_btn = None
    for selector in connect_selectors:
        try:
            locator = page.locator(selector).first
            if await locator.count() > 0 and await locator.is_visible():
                connect_btn = locator
                break
        except Exception:
            continue
    
    # Try "More" dropdown if no direct Connect button
    if not connect_btn:
        more_btn = page.locator('button[aria-label="More actions"]').first
        if await more_btn.count() > 0 and await more_btn.is_visible():
            await _highlight_and_click(more_btn, "More actions")
            await asyncio.sleep(1)
            connect_btn = page.locator('div[role="menuitem"]:has-text("Connect")').first
            if await connect_btn.count() == 0:
                logging.warning("Connect button not found in dropdown")
                return False
        else:
            logging.warning("Connect button not found on page")
            return False
    
    await connect_btn.scroll_into_view_if_needed()
    await asyncio.sleep(0.5)
    await _highlight_and_click(connect_btn, "Connect")
    await asyncio.sleep(2)
    
    # Add note if available
    add_note_btn = page.locator('button:has-text("Add a note")').first
    if await add_note_btn.count() > 0:
        await _highlight_and_click(add_note_btn, "Add a note")
        await asyncio.sleep(1)
    
    note_textarea = page.locator('textarea[name="message"], textarea#custom-message').first
    if await note_textarea.count() > 0:
        await note_textarea.fill(note)
        logging.info("Filled note: %s...", note[:50])
        await asyncio.sleep(1)
    
    if stop_at_note:
        logging.info("--stop-at-note: Stopping before sending")
        return False
    
    # Send
    send_btn = page.locator('button:has-text("Send")').first
    if await send_btn.count() > 0:
        await _highlight_and_click(send_btn, "Send")
        await asyncio.sleep(2)
        logging.info("Connection request sent to %s", name)
        return True
    
    logging.warning("Send button not found")
    return False


async def _send_connections_async(
    config: AppConfig, sheet: SheetClient, limit: int, dry_run: bool = False, stop_at_note: bool = False, target_row: int | None = None
) -> None:
    """Main async loop for sending connection requests."""
    logging.info("Starting send run (limit=%s, dry_run=%s, target_row=%s)", limit, dry_run, target_row)
    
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
                if consecutive_errors >= CONSECUTIVE_ERROR_LIMIT:
                    logging.error("Aborting: %d consecutive errors", consecutive_errors)
                    break
                await _sleep_between()
                continue
            
            if await _is_page_not_found(page):
                sheet.mark_error(url, ERROR_TAG_PAGE_NOT_FOUND, "Profile not found")
                consecutive_errors += 1
                if consecutive_errors >= CONSECUTIVE_ERROR_LIMIT:
                    logging.error("Aborting: %d consecutive errors", consecutive_errors)
                    break
                await _sleep_between()
                continue
            
            consecutive_errors = 0
            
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
            
            # Render and send
            note, note_error = render_note(config, row.payload)
            if note_error:
                logging.warning("Note error for %s: %s", name, note_error)
                sheet.mark_error(url, ERROR_TAG_UNKNOWN, f"Note error: {note_error}", check.connections_text)
                await _sleep_between()
                continue
            
            success = await _send_connection_request(page, name, note, stop_at_note)
            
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
