"""
Configuration module for LinkedIn automation.

This module handles loading and validating configuration from YAML files.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SheetConfig:
    sheet_id: str
    source_worksheet: str
    worksheet: str


@dataclass(frozen=True)
class CredentialsConfig:
    service_account_file: Path


@dataclass(frozen=True)
class LimitsConfig:
    daily_batch_size: int
    weekly_cap: int
    stale_days: int


@dataclass(frozen=True)
class FilterConfig:
    min_connections: int
    require_current_role: bool


@dataclass(frozen=True)
class NoteConfig:
    template: str


@dataclass(frozen=True)
class ChromeConfig:
    user_data_dir: Path
    profile_dir: str


@dataclass(frozen=True)
class PathsConfig:
    exports_dir: Path
    logs_dir: Path


@dataclass(frozen=True)
class SheetSchema:
    columns: list[str]


@dataclass(frozen=True)
class AppConfig:
    sheet: SheetConfig
    credentials: CredentialsConfig
    limits: LimitsConfig
    filters: FilterConfig
    notes: NoteConfig
    chrome: ChromeConfig
    paths: PathsConfig
    schema: SheetSchema


class ConfigError(RuntimeError):
    pass
