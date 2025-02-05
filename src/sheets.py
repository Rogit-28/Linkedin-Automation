"""
Google Sheets integration module.

This module provides a client for interacting with Google Sheets to track
LinkedIn connection request status.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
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


class SheetClient:
    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._client = gspread.service_account(
            filename=str(config.credentials.service_account_file)
        )
        self._spreadsheet = self._client.open_by_key(config.sheet.sheet_id)
        self._sheet = self._spreadsheet.worksheet(config.sheet.worksheet)

    def fetch_planned(self, limit: int) -> list[SheetRow]:
        """Fetch rows with Planned status."""
        raise NotImplementedError

    def mark_sent(self, linkedin_url: str, note: str, connections: str) -> bool:
        """Mark a row as sent."""
        raise NotImplementedError
