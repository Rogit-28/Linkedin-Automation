"""
LinkedIn Automation Package.

A tool for automating LinkedIn connection requests with intelligent
profile filtering, Google Sheets integration, and rate limiting.

Modules:
    cli: Command-line interface and entry point
    config: Configuration loading and validation
    linkedin: Playwright-based browser automation
    sheets: Google Sheets integration for tracking
    sync: CSV export reconciliation
    templates: Connection note templating
    utils: Logging and utility functions

Usage:
    python -m src.cli send --limit 10
    python -m src.cli init-sheet
    python -m src.cli sync
"""

__version__ = "1.0.0"
__author__ = "LinkedIn Automation Team"
