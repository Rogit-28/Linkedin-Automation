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
    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._client = gspread.service_account(
            filename=str(config.credentials.service_account_file)
        )
        self._spreadsheet = self._client.open_by_key(config.sheet.sheet_id)
        self._sheet = self._spreadsheet.worksheet(config.sheet.worksheet)
        self._columns = config.schema.columns
        self._column_index = {name: idx + 1 for idx, name in enumerate(self._columns)}
        self._cached_rows: list[dict[str, Any]] | None = None

    def _invalidate_cache(self) -> None:
        self._cached_rows = None

    def _get_all_rows(self) -> list[dict[str, Any]]:
        if self._cached_rows is None:
            self._cached_rows = self._sheet.get_all_records()
        return self._cached_rows

    def fetch_planned(self, limit: int) -> list[SheetRow]:
        """Fetch rows with Planned status."""
        rows = self._get_all_rows()
        planned = []
        for idx, payload in enumerate(rows, start=2):
            if payload.get("Status") == STATUS_PLANNED:
                planned.append(SheetRow(row_index=idx, payload=payload))
            if len(planned) >= limit:
                break
        return planned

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

    def mark_sent(self, linkedin_url: str, note: str, connections: str) -> bool:
        """Mark a row as sent."""
        raise NotImplementedError

    def mark_skipped(self, linkedin_url: str, reason: str, connections: str) -> bool:
        """Mark a row as skipped."""
        raise NotImplementedError

    def mark_error(self, linkedin_url: str, error_tag: str, reason: str, connections: str = "") -> bool:
        """Mark a row as error."""
        raise NotImplementedError
