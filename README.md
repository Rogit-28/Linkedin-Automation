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

## License

MIT License - See LICENSE file for details.
