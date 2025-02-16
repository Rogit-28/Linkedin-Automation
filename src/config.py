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


def load_config(path: str | Path = "config.yaml") -> AppConfig:
    """Load configuration from YAML file."""
    import os
    import yaml
    
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"Config file not found: {path}")
    
    with open(path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    
    def get_path(value: str) -> Path:
        """Resolve path with environment variable support."""
        if value.startswith("$"):
            env_var = value[1:].split("/")[0].split("\\")[0]
            env_value = os.environ.get(env_var, "")
            value = value.replace(f"${env_var}", env_value)
        return Path(value)
    
    sheet = SheetConfig(
        sheet_id=raw["sheet"]["id"],
        source_worksheet=raw["sheet"]["source_worksheet"],
        worksheet=raw["sheet"]["worksheet"],
    )
    
    credentials = CredentialsConfig(
        service_account_file=get_path(raw["credentials"]["service_account_file"]),
    )
    
    limits = LimitsConfig(
        daily_batch_size=raw["limits"]["daily_batch_size"],
        weekly_cap=raw["limits"]["weekly_cap"],
        stale_days=raw["limits"]["stale_days"],
    )
    
    filters = FilterConfig(
        min_connections=raw["filters"]["min_connections"],
        require_current_role=raw["filters"]["require_current_role"],
    )
    
    notes = NoteConfig(template=raw["notes"]["template"])
    
    chrome = ChromeConfig(
        user_data_dir=get_path(raw["chrome"]["user_data_dir"]),
        profile_dir=raw["chrome"]["profile_dir"],
    )
    
    paths = PathsConfig(
        exports_dir=get_path(raw["paths"]["exports_dir"]),
        logs_dir=get_path(raw["paths"]["logs_dir"]),
    )
    
    # Handle both "schema" and "sheets" keys for columns
    columns_data = raw.get("schema", raw.get("sheets", {}))
    schema = SheetSchema(columns=columns_data.get("columns", []))
    
    return AppConfig(
        sheet=sheet,
        credentials=credentials,
        limits=limits,
        filters=filters,
        notes=notes,
        chrome=chrome,
        paths=paths,
        schema=schema,
    )
