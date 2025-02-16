"""
Google Sheets integration module.

This module provides a client for interacting with Google Sheets to track
LinkedIn connection request status.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import gspread

from .config import AppConfig


@dataclass
class SheetRow:
    row_index: int
    payload: dict[str, Any]


STATUS_PLANNED = "Planned"
STATUS_PENDING_SEND = "PendingSend"
STATUS_SENT = "Sent"
STATUS_ACCEPTED = "Accepted"
STATUS_STALE = "Stale"
STATUS_SKIPPED = "Skipped"
STATUS_ERROR = "Error"

ERROR_TAG_TIMEOUT = "timeout"
ERROR_TAG_PAGE_NOT_FOUND = "page_not_found"
ERROR_TAG_SELECTOR_MISSING = "selector_missing"
ERROR_TAG_UNKNOWN = "unknown"


class SheetClient:
    def __init__(self, config: AppConfig, skip_tracker: bool = False) -> None:
        self._config = config
        self._client = gspread.service_account(
            filename=str(config.credentials.service_account_file)
        )
        self._spreadsheet = self._client.open_by_key(config.sheet.sheet_id)
        self._sheet = None
        if not skip_tracker:
            self._sheet = self._spreadsheet.worksheet(config.sheet.worksheet)
        self._columns = config.schema.columns
        self._column_index = {name: idx + 1 for idx, name in enumerate(self._columns)}
        self._cached_rows: list[dict[str, Any]] | None = None

    def _invalidate_cache(self) -> None:
        self._cached_rows = None

    def _get_all_rows(self) -> list[dict[str, Any]]:
        if self._sheet is None:
            return []
        if self._cached_rows is None:
            self._cached_rows = self._sheet.get_all_records()
        return self._cached_rows

    def find_row_by_url(self, linkedin_url: str) -> int | None:
        """Find row index by LinkedIn URL."""
        normalized = linkedin_url.strip().lower()
        rows = self._get_all_rows()
        for idx, payload in enumerate(rows, start=2):
            row_url = str(payload.get("Linkedin url", "")).strip().lower()
            if row_url == normalized:
                return idx
        return None

    def fetch_planned(self, limit: int) -> list[SheetRow]:
        """Fetch rows with Planned status."""
        rows = self._get_all_rows()
        planned = []
        for idx, payload in enumerate(rows, start=2):
            status = payload.get("Status", "").strip()
            if status in (STATUS_PLANNED, STATUS_PENDING_SEND, "", None):
                if payload.get("Linkedin url"):
                    planned.append(SheetRow(row_index=idx, payload=payload))
            if len(planned) >= limit:
                break
        return planned

    def fetch_row_by_index(self, row_index: int) -> SheetRow | None:
        """Fetch a specific row by its sheet index (1-indexed, header is row 1)."""
        rows = self._get_all_rows()
        # row_index 2 = first data row (index 0 in list)
        data_index = row_index - 2
        if data_index < 0 or data_index >= len(rows):
            logging.warning("Row %d not found (valid range: 2-%d)", row_index, len(rows) + 1)
            return None
        payload = rows[data_index]
        return SheetRow(row_index=row_index, payload=payload)

    def fetch_sent_rows(self) -> list[SheetRow]:
        """Fetch all rows with Sent status."""
        rows = self._get_all_rows()
        sent_rows = []
        for idx, payload in enumerate(rows, start=2):
            if payload.get("Status") == STATUS_SENT:
                sent_rows.append(SheetRow(row_index=idx, payload=payload))
        return sent_rows

    def count_sent_since(self, since: datetime) -> int:
        """Count rows sent since the given datetime."""
        rows = self._get_all_rows()
        count = 0
        for payload in rows:
            if payload.get("Status") != STATUS_SENT:
                continue
            sent_date_str = payload.get("Date Sent")
            if not sent_date_str:
                continue
            try:
                sent_date = datetime.strptime(str(sent_date_str), "%Y-%m-%d %H:%M:%S").replace(
                    tzinfo=timezone.utc
                )
            except ValueError:
                continue
            if sent_date >= since:
                count += 1
        return count

    def update_row(self, row_index: int, updates: dict[str, Any]) -> None:
        """Update specific cells in a row."""
        if not updates or self._sheet is None:
            return
        cell_updates = []
        for key, value in updates.items():
            if key not in self._column_index:
                continue
            col = self._column_index[key]
            cell_updates.append(gspread.Cell(row_index, col, value))
        if cell_updates:
            self._sheet.update_cells(cell_updates)
            self._invalidate_cache()

    def update_row_by_url(self, linkedin_url: str, updates: dict[str, Any]) -> bool:
        """Update a row by LinkedIn URL."""
        row_index = self.find_row_by_url(linkedin_url)
        if row_index is None:
            logging.error("Row not found for URL: %s", linkedin_url)
            return False
        self.update_row(row_index, updates)
        return True

    def mark_sent(self, linkedin_url: str, note: str, connections: str) -> bool:
        """Mark a row as sent."""
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        return self.update_row_by_url(linkedin_url, {
            "Status": STATUS_SENT,
            "Date Sent": now,
            "Last Checked": now,
            "Notes": note,
            "Connections Count": connections,
        })

    def mark_skipped(self, linkedin_url: str, reason: str, connections: str) -> bool:
        """Mark a row as skipped."""
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        return self.update_row_by_url(linkedin_url, {
            "Status": STATUS_SKIPPED,
            "Last Checked": now,
            "Notes": reason,
            "Connections Count": connections,
        })

    def mark_error(self, linkedin_url: str, error_tag: str, reason: str, connections: str = "") -> bool:
        """Mark a row as error."""
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        return self.update_row_by_url(linkedin_url, {
            "Status": STATUS_ERROR,
            "Last Checked": now,
            "Notes": reason,
            "Error Tag": error_tag,
            "Connections Count": connections,
        })

    def mark_accepted(self, row_index: int) -> None:
        """Mark a row as accepted."""
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        self.update_row(row_index, {
            "Status": STATUS_ACCEPTED,
            "Date Accepted": now,
            "Last Checked": now,
        })

    def mark_stale(self, row_index: int) -> None:
        """Mark a row as stale."""
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        self.update_row(row_index, {
            "Status": STATUS_STALE,
            "Last Checked": now,
        })

    # -------------------------------------------------------------------------
    # Tracker initialization methods
    # -------------------------------------------------------------------------

    def tracker_exists(self) -> bool:
        """Check if tracker worksheet exists."""
        try:
            self._spreadsheet.worksheet(self._config.sheet.worksheet)
            return True
        except gspread.WorksheetNotFound:
            return False

    def get_source_rows(self) -> list[dict[str, Any]]:
        """Read all rows from the source worksheet."""
        source = self._spreadsheet.worksheet(self._config.sheet.source_worksheet)
        return source.get_all_records()

    def pull_from_main(self, dry_run: bool = False, refresh: bool = False) -> int:
        """Pull rows from main sheet into tracker."""
        source_rows = self.get_source_rows()
        
        if dry_run:
            logging.info("[DRY RUN] Would add %d rows", len(source_rows))
            return len(source_rows)
        
        # TODO: Implement actual row creation
        logging.info("Pull from main not fully implemented")
        return 0
