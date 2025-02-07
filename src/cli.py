"""
Command-line interface module.

This module provides the CLI entry point for the LinkedIn automation tool.
It handles argument parsing, command routing, and orchestration of the
various automation workflows.
"""
from __future__ import annotations

import argparse
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="LinkedIn outreach automation")
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config YAML (default: config.yaml)",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # init-sheet command
    init_parser = subparsers.add_parser(
        "init-sheet",
        help="Initialize tracker sheet from main data",
    )
    init_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without making changes",
    )

    # send command
    send_parser = subparsers.add_parser("send", help="Send connection requests")
    send_parser.add_argument(
        "--limit",
        type=int,
        help="Max profiles to process (default: from config)",
    )
    send_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate sending without actually sending requests",
    )

    # sync command
    sync_parser = subparsers.add_parser("sync", help="Sync weekly exports")
    sync_parser.add_argument(
        "--export-file",
        type=Path,
        help="Path to LinkedIn connections export CSV",
    )

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    print(f"Command: {args.command}")


if __name__ == "__main__":
    main()
