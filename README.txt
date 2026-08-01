================================================================================
                              HawkEye
                    Personal Price Tracker

                            /‾‾\
             ______________ |o o| ______________
            |                                |
            |       Watch prices.            |
            |       Catch deals.             |
            |                                |
            |________________________________|

         Banner: assets/hawkeye-banner.svg
================================================================================

WHAT IS HAWKEYE?
────────────────
HawkEye is a personal, single-user price tracking system for e-commerce
platforms. It periodically explores categories you configure, captures
price snapshots for every item it sees, and detects deals that exceed
your custom discount thresholds. All data lives locally on your machine
— no cloud, no accounts, no subscription.

CURRENT STATUS: MVP Development (Feature 001-price-tracker)
Target platform: Mercado Libre Mexico (MLM)
Future platform:  Amazon (deferred — requires PA-API Associates account)


HOW IT WORKS
────────────
1. You configure your Mercado Libre credentials and pick categories
   to track (e.g., Electronics, Sports).
2. Once a day, Windows Task Scheduler wakes your notebook, runs the
   one-shot exploration inside WSL2, and puts the machine back to sleep.
3. The system fetches the top 100 items per category, computes discount
   percentages, and marks deals based on your thresholds.
4. You open the local dashboard (http://localhost:8000) to see deals,
   filter by category/date/percentage, and view full price history
   charts for any tracked product.


ARCHITECTURE
────────────
Hexagonal (ports & adapters). Pure domain layer with no knowledge of
HTTP, SQL, or HTML.

Layer              | What it does
───────────────────┼──────────────────────────────────────────
domain/            | Entities (Product, PriceSnapshot, Threshold)
                   | Business logic (discount calc, deal detection)
application/       | Use cases + abstract ports (PlatformAdapter)
adapters/          | Mercado Libre API client, SQLite repos, scheduler
api/               | FastAPI + Jinja2 dashboard (localhost only)

Stack: Python 3.11+ · FastAPI · SQLAlchemy · SQLite · HTTPX · Pydantic


SETUP (WIP — Quickstart: specs/001-price-tracker/quickstart.md)
────────────────────────────────────────────────────────────────
# Prerequisites
- Windows 10/11 with WSL2 enabled
- Python 3.11+ inside WSL2
- Mercado Libre developer account (registered app for OAuth creds)

# Install
git clone <repo-url> hawkeye
cd hawkeye
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Configure
python -m hawkeye config setup           # OAuth + category + thresholds

# Run once
python -m hawkeye.run_once               # manual exploration

# Dashboard
python -m hawkeye dashboard              # http://localhost:8000


PROJECT STRUCTURE
─────────────────
hawkeye/
├── assets/                       # Banner, icons
│   └── hawkeye-banner.svg
├── src/hawkeye/
│   ├── domain/                   # Pure business logic
│   │   ├── models.py
│   │   └── services.py           # DiscountCalculator, OfferDetector
│   ├── application/
│   │   ├── ports.py              # PlatformAdapter ABC, repositories
│   │   └── use_cases.py          # ExploreAndDetectDeals, etc.
│   ├── adapters/
│   │   ├── mercadolibre/         # ML API client + normalizer
│   │   ├── sql/                  # SQLAlchemy ORM + Alembic
│   │   └── scheduler/            # One-shot CLI entry point
│   ├── api/                      # FastAPI dashboard
│   │   ├── app.py
│   │   ├── routes/
│   │   └── templates/
│   └── config.py
├── tests/
│   ├── unit/
│   ├── integration/
│   └── contract/
├── specs/001-price-tracker/      # Feature design docs
│   ├── spec.md
│   ├── plan.md
│   ├── research.md
│   ├── data-model.md
│   ├── quickstart.md
│   ├── tasks.md
│   └── contracts/
├── requirements.txt
└── instructions.md


MVP SCOPE (Feature 001)
───────────────────────
 User Story 1 (P1) — Detect deals by discount threshold
 User Story 2 (P2) — View price history & charts
 User Story 4 (P2) — Configure platforms, categories, thresholds

 Deferred: User Story 3 (P3) — Cross-platform comparison (requires Amazon)


LICENSE
───────
MIT License

Copyright (c) 2026 HawkEye Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.


Built with Python · FastAPI · SQLite · Chart.js
================================================================================
