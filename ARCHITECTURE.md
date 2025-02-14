# Architectural Analysis

## Executive Summary

This is a single-purpose automation system for LinkedIn outreach. The architecture follows clean separation of concerns with a CLI entry point, domain-specific modules, and external service integrations.

---

## 1. System Structure

```
src/
├── __init__.py          # Package marker
├── cli.py               # Entry point, argument parsing, orchestration
├── config.py            # Configuration loading, validation, dataclasses
├── linkedin.py          # Playwright automation, profile checks, send logic
├── sheets.py            # Google Sheets CRUD, status transitions
├── sync.py              # CSV export reconciliation
├── templates.py         # Note rendering
└── utils.py             # Logging, directory setup
```

### Dependency Graph

```
cli.py
  ├── config.py
  ├── linkedin.py
  │     ├── config.py
  │     ├── sheets.py
  │     └── templates.py
  ├── sheets.py
  │     └── config.py
  ├── sync.py
  │     ├── config.py
  │     └── sheets.py
  └── utils.py
        └── config.py
```

---

## 2. Data Flow

### Send Flow

```
[Google Sheet: Source] --> SheetClient.pull_from_main() --> [Tracker Sheet]
                                                                  |
                                                                  v
[CLI: send] --> SheetClient.fetch_planned() --> LinkedInAutomation
                                                       |
                                                       v
                                              [Profile Check]
                                                       |
                                                       v
                                              [Send Connection]
                                                       |
                                                       v
                                              SheetClient.mark_sent()
```

### Sync Flow

```
[LinkedIn CSV Export] --> SyncService.reconcile()
                                  |
                                  v
                         [Compare URLs with Tracker]
                                  |
                                  v
                         SheetClient.mark_accepted()
```

---

## 3. Error Handling

The system uses error tags to classify failures:

| Tag | Description |
|-----|-------------|
| `timeout` | Page load or action timeout |
| `page_not_found` | Profile doesn't exist |
| `selector_missing` | UI element not found |
| `unknown` | Unexpected error |

Consecutive error limit (3) prevents runaway failures.

---

## 4. Security Considerations

### Protected Files
- `service_account.json` - Google Cloud credentials
- `config.yaml` - Contains real Sheet ID
- `chrome_profile/` - LinkedIn session cookies

### Environment Variables
Sensitive values can be set via environment:
- `LINKEDIN_SHEET_ID`
- `LINKEDIN_SERVICE_ACCOUNT_FILE`
