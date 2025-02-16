# LinkedIn Connection Automation

A Python-based automation tool for sending personalized LinkedIn connection requests with intelligent profile filtering and Google Sheets tracking.

## Features

- **Automated Connection Requests**: Send personalized connection requests with custom notes
- **Profile Quality Filtering**: Skip low-quality profiles based on connection count and current role
- **Google Sheets Integration**: Track all requests, acceptances, and status in a centralized spreadsheet
- **Rate Limiting**: Enforce weekly caps and human-like delays to avoid detection
- **Export Sync**: Reconcile tracker with LinkedIn data exports to identify accepted connections
- **Headed Mode**: Visible browser for manual CAPTCHA resolution and compliance

## Quick Start

### 1. Prerequisites

- Python 3.12+
- Google Cloud service account with Sheets API access
- Chrome or Chromium profile directory available (recommended for persistent login)

### 2. Installation

```bash
# Clone and install dependencies
git clone <repo-url>
cd linkedin-automation
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium
```

### 3. Configuration

```bash
# Copy example config
cp config.example.yaml config.yaml

# Edit with your settings
# - Add your Google Sheet ID
# - Configure service account path
# - Adjust rate limits as needed
```

### 4. Usage Examples

```bash
# Initialize tracker sheet from source data
python -m src.cli init-sheet

# Send connection requests (default batch size from config)
python -m src.cli send

# Dry run - see what would be sent without sending
python -m src.cli send --dry-run

# Limit number of profiles to process
python -m src.cli send --limit 5

# Sync with LinkedIn export to mark accepted connections
python -m src.cli sync --export-file connections.csv
```

## Status Values

The tracker uses these status values:

| Status | Description |
|--------|-------------|
| `Planned` | Ready to send |
| `PendingSend` | Send in progress |
| `Sent` | Request sent successfully |
| `Accepted` | Connection accepted |
| `Stale` | No response after 30 days |
| `Skipped` | Didn't meet quality filters |
| `Error` | Error during processing |

## Important Notes

### Browser Profile Persistence

This tool uses a persistent Chrome profile to maintain your LinkedIn session. This is important because:

1. **Session Persistence**: You won't need to log in for every run
2. **Detection Avoidance**: Reusing the same profile reduces suspicious behavior
3. **CAPTCHA Memory**: LinkedIn remembers trusted devices

> **Warning**: Never share or commit your `chrome_profile/` directory - it contains your LinkedIn session data.

### Weekly Limits

LinkedIn has rate limits on connection requests. This tool enforces:
- Configurable weekly cap (default: 200/week)
- Daily batch size limits
- Random delays between requests

## Troubleshooting

### Login Required
If you see "LOGIN REQUIRED" in logs, manually log into LinkedIn in the browser window.

### CAPTCHA
The script pauses when CAPTCHA is detected. Solve it manually and the script continues.

## Project Structure

```
linkedin-automation/
├── src/
│   ├── __init__.py      # Package init
│   ├── cli.py           # Command-line interface
│   ├── config.py        # Configuration loader
│   ├── linkedin.py      # Browser automation
│   ├── sheets.py        # Google Sheets API
│   ├── sync.py          # Export reconciliation
│   ├── templates.py     # Note templating
│   └── utils.py         # Logging utilities
├── config.example.yaml  # Config template
├── requirements.txt     # Dependencies
└── README.md
```

## License

MIT License - See LICENSE file for details.

---

**Version**: 1.0.0
