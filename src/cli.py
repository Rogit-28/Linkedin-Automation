"""
Command-line interface module.

This module provides the CLI entry point for the LinkedIn automation tool.
It handles argument parsing, command routing, and orchestration of the
various automation workflows.
"""
from __future__ import annotations

import argparse
import logging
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
    init_parser.add_argument(
        "--refresh",
        action="store_true",
        help="Only add new rows not already in tracker",
    )

    # send command
    send_parser = subparsers.add_parser("send", help="Send connection requests")
    send_parser.add_argument(
        "--limit",
        type=int,
        help="Max profiles to process (default: from config)",
    )
    send_parser.add_argument(
        "--row",
        type=int,
        help="Specific row number to process (sheet row, not 0-indexed)",
    )
    send_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate sending without actually sending requests",
    )
    send_parser.add_argument(
        "--stop-at-note",
        action="store_true",
        help="Stop after filling note for testing",
    )

    # sync command
    sync_parser = subparsers.add_parser("sync", help="Sync weekly exports")
    sync_parser.add_argument(
        "--export-file",
        type=Path,
        help="Path to LinkedIn connections export CSV",
    )

    return parser


def cmd_init_sheet(args, config):
    """Handle init-sheet command."""
    from .sheets import SheetClient
    
    sheet = SheetClient(config, skip_tracker=True)
    count = sheet.pull_from_main(dry_run=args.dry_run, refresh=args.refresh)
    logging.info("Added %d rows to tracker", count)


def cmd_send(args, config):
    """Handle send command."""
    from .sheets import SheetClient
    from .linkedin import send_connections
    
    sheet = SheetClient(config)
    limit = args.limit or config.limits.daily_batch_size
    row = getattr(args, 'row', None)
    send_connections(config, sheet, limit, args.dry_run, args.stop_at_note, target_row=row)


def cmd_sync(args, config):
    """Handle sync command."""
    from .sheets import SheetClient
    from .sync import sync_exports
    
    sheet = SheetClient(config)
    sync_exports(config, sheet, args.export_file)


def main() -> None:
    from .config import load_config
    from .utils import setup_logging
    
    parser = build_parser()
    args = parser.parse_args()
    
    # Load config
    config = load_config(args.config)
    
    # Setup logging
    setup_logging(config.paths.logs_dir)
    
    # Route to command handler
    if args.command == "init-sheet":
        cmd_init_sheet(args, config)
    elif args.command == "send":
        cmd_send(args, config)
    elif args.command == "sync":
        cmd_sync(args, config)


if __name__ == "__main__":
    main()
