<div align="center">
  <img src="assets/hawkeye-banner.svg" alt="HawkEye" width="100%" style="max-width: 1280px;">
  <br><br>
  <p style="font-size: 12px; letter-spacing: 3px; color: #5b7092;">WATCH PRICES. CATCH DEALS.</p>
</div>

<br>

Personal price tracker that explores your configured Liverpool (liverpool.com.mx) categories once a day, captures price snapshots for every item it sees, computes discount percentages using official reference prices (falling back to all-time historical maximum), and detects deals exceeding hierarchical thresholds. Fully local — runs on your own notebook, no cloud, no subscription.

**MVP target**: Liverpool (liverpool.com.mx) via web scraping (Playwright). Mercado Libre and Amazon deferred.

## Stack

- **Backend**: Python 3.11+
- **Dashboard**: FastAPI + Uvicorn + Jinja2
- **Storage**: SQLite + SQLAlchemy + Alembic
- **Validation**: Pydantic (strict boundary normalization per platform)
- **HTTP client**: Playwright (headless Chromium) for Liverpool scraping
- **Scheduler**: Windows Task Scheduler → `wsl.exe` (one-shot, no daemon)
- **Secrets**: Windows Credential Manager (via `keyring`) or `.env` fallback
- **Charts**: Chart.js (vanilla JS, no framework)
- **Architecture**: Hexagonal (ports & adapters), SOLID, English-only naming

## Project structure

```
specs/001-price-tracker/       # Feature design artifacts
├── spec.md                    # User stories, FRs, success criteria
├── plan.md                    # Implementation plan + constitution check
├── research.md                # Technical decisions & rationale
├── data-model.md              # Entities, schema, state transitions
├── quickstart.md              # Validation scenarios (V1-V7)
├── tasks.md                   # 54 implementation tasks
└── contracts/
    └── platform-adapter.md    # PlatformAdapter ABC contract

src/hawkeye/
├── domain/                    # Pure business logic
│   ├── models.py              # Product, PriceSnapshot, Threshold, Run
│   └── services.py            # DiscountCalculator, OfferDetector
├── application/
│   ├── ports.py               # PlatformAdapter (ABC), normalized models
│   └── use_cases.py           # ExploreAndDetectDeals, GetOffers
├── adapters/
│   ├── liverpool/             # Liverpool scraper (Playwright) + normalizer
│   ├── sql/                   # SQLAlchemy ORM + Alembic + repositories
│   ├── scheduler/             # run_once.py (one-shot CLI)
│   └── secrets.py             # Credential Manager / .env adapter
├── api/                       # FastAPI
│   ├── app.py
│   ├── routes/                # offers, products, config, runs
│   └── templates/             # dashboard, product detail, config wizard
└── config.py

tests/
├── unit/                      # DiscountCalculator, ThresholdResolver
├── integration/               # Exploration pipeline
└── contract/                  # ML adapter normalization (constitution req)
```

## User flow

1. Configure Liverpool categories to track (no credentials needed for the MVP)
2. Windows Task Scheduler wakes the notebook once a day, runs `wsl.exe python -m hawkeye.run_once`, and returns to sleep
3. System fetches the top 100 items per active category, normalizes data, computes discounts
4. Deals exceeding your hierarchical thresholds (global → platform → category → item) appear on the dashboard
5. Open any product detail to view a full price history chart with deal highlights
6. Filter offers by platform, category, date range, and minimum discount percentage
7. Review run history to diagnose errors (rate limits, expired credentials, failed categories)

## Setup

```bash
# Prerequisites: Windows 10/11 with WSL2, Python 3.11+ inside WSL2
git clone https://github.com/rbarcenas-mx/hawkeye.git
cd hawkeye
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Configure credentials & categories
python -m hawkeye config setup

# Run exploration once (manual)
python -m hawkeye.run_once

# Start the dashboard (http://localhost:8000)
python -m hawkeye dashboard

# Run tests
pytest tests/ -v
```

See `specs/001-price-tracker/quickstart.md` for detailed validation scenarios.

## Windows Task Scheduler setup

Run the exploration once a day by registering a task that wakes the machine and invokes the one-shot CLI. From PowerShell (Admin):

```powershell
$action = New-ScheduledTaskAction -Execute "wsl.exe" `
  -Argument "-d Ubuntu -- python -m hawkeye.run_once"
$trigger = New-ScheduledTaskTrigger -Daily -At 3am
$settings = New-ScheduledTaskSettingsSet -WakeToRun -AllowStartIfOnBatteries
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask -TaskName "HawkEye Daily Run" `
  -Action $action -Trigger $trigger -Settings $settings -Principal $principal
```

Adjust `-d Ubuntu` to your WSL distro and `-At 3am` to your preferred time. If the machine is off at the scheduled time, the task runs as soon as possible on the next wake.

## Specification

The project follows the speckit workflow. All design artifacts live in `specs/001-price-tracker/`:

| Document | Content |
|----------|---------|
| `spec.md` | 17 FRs, 4 user stories (1 deferred), 7 success criteria, 14 assumptions |
| `plan.md` | Technical context, constitution check (15/15 gates pass), project structure |
| `research.md` | 7 decisions: ML API, one-shot scheduler, SQLite WAL, FastAPI, Chart.js, config, extensibility |
| `data-model.md` | 6 entities, ERD, validation rules, state transitions, threshold resolution |
| `contracts/platform-adapter.md` | PlatformAdapter ABC with ML implementation + contract test |
| `tasks.md` | 54 tasks across 6 phases (Setup → Foundational → US4 → US1 → US2 → Polish) |

## License

MIT — see [LICENSE](LICENSE)
