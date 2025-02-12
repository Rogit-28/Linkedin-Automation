"""
Export synchronization module.

This module reconciles the tracker sheet with LinkedIn data exports.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .config import AppConfig
from .sheets import SheetClient, STATUS_SENT


def _normalize_linkedin_url(value: str) -> str:
    """Normalize URL for comparison."""
    return value.strip().lower().split("?")[0].rstrip("/")


def _load_connections_csv(path: Path) -> set[str]:
    """Load accepted connections from CSV export."""
    df = pd.read_csv(path)
    urls = set()
    
    # LinkedIn exports use "Profile Url" or similar column
    url_column = None
    for col in df.columns:
        if "url" in col.lower() or "profile" in col.lower():
            url_column = col
            break
    
    if url_column is None:
        logging.warning("No URL column found in export")
        return urls
    
    for url in df[url_column].dropna().astype(str):
        urls.add(_normalize_linkedin_url(url))
    
    return urls


def sync_exports(config: AppConfig, sheet: SheetClient, export_file: Path | None = None) -> None:
    """Synchronize tracker with LinkedIn exports."""
    logging.info("Starting sync...")
    
    if export_file is None:
        logging.warning("No export file specified")
        return
    
    if not export_file.exists():
        logging.error("Export file not found: %s", export_file)
        return
    
    accepted_urls = _load_connections_csv(export_file)
    logging.info("Loaded %d connections from export", len(accepted_urls))
    
    sent_rows = sheet.fetch_sent_rows()
    if not sent_rows:
        logging.info("No sent rows to sync")
        return
    
    now = datetime.now(timezone.utc)
    accepted_count = 0
    stale_count = 0
    
    for row in sent_rows:
        url = row.payload.get("Linkedin url")
        if not url:
            continue
        
        normalized = _normalize_linkedin_url(str(url))
        
        if normalized in accepted_urls:
            sheet.mark_accepted(row.row_index)
            accepted_count += 1
            continue
        
        # Check for stale
        sent_date_str = row.payload.get("Date Sent")
        if sent_date_str:
            try:
                sent_date = datetime.strptime(sent_date_str, "%Y-%m-%d %H:%M:%S").replace(
                    tzinfo=timezone.utc
                )
                age_days = (now - sent_date).days
                if age_days >= config.limits.stale_days:
                    sheet.mark_stale(row.row_index)
                    stale_count += 1
            except ValueError:
                pass
    
    logging.info("Sync complete: %d accepted, %d stale", accepted_count, stale_count)
