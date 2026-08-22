# Implementation Plan: Personal Price Tracker

**Branch**: `001-price-tracker` | **Date**: 2026-08-01 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-price-tracker/spec.md`

## Summary

Personal price tracking system for a single user. Explores configurable Liverpool categories once daily, captures price snapshots for up to 100 organic items per category, computes discount percentages using official reference prices (falling back to all-time historical maximum), detects deals exceeding hierarchical thresholds (global → platform → category → item), and presents results in a local web dashboard with price history charts. Runs via WSL2 on a Windows notebook, triggered by Task Scheduler. SQLite persistence, hexagonal architecture (PVP MVP: Python + FastAPI + SQLite).

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: FastAPI (dashboard API), Uvicorn (ASGI server), SQLAlchemy + Alembic (ORM + migrations), HTTPX (dashboard HTTP), Playwright + BeautifulSoup4 (HTML scraping of Liverpool category/product pages), Pydantic (boundary data validation), Jinja2 (templates), Chart.js (price history charts)

**Storage**: SQLite (single local file on disk; PostgreSQL migration path per constitution if data volume justifies it)

**Testing**: pytest + pytest-asyncio; minimum 1 contract test per platform adapter (constitution); unit tests for discount calculation

**Target Platform**: Linux via WSL2 on Windows notebook; one-shot invocation via Windows Task Scheduler → `wsl.exe python -m hawkeye.run_once` (process starts → runs → exits; no daemon); dashboard on localhost:8000 (no network exposure)

**Project Type**: web-service + scheduled-job (single process, hexagonal architecture)

**Performance Goals**: deals list filtered by platform/category/date range served in <5s (SC-003); exploration of ~20 categories × 100 items completed within a single daily run window

**Constraints**: local-only (FR-017), single-user, no multi-user auth, one-shot invocation model (no persistent daemon), SQLite concurrency managed via single-writer process (runs are serial, dashboard is read-only), credentials in Windows Credential Manager or restricted .env, no Docker required (optional)

**Scale/Scope**: 1 user, ~20 categories, ~2,000 items/day, ~500 items/week (SC-002), 12-month retention window with automatic pruning

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| **Python + SQLite** | ✅ PASS | Python 3.11+, SQLite initial DB |
| **Hexagonal architecture** | ✅ PASS | Domain entities pure; ports defined; adapters for Liverpool, SQL, scheduler |
| **Layer separation** | ✅ PASS | Ingestion (adapters) → business logic (domain services) → persistence (repos) → presentation (FastAPI) |
| **SOLID / DI** | ✅ PASS | Domain depends on ports (PlatformAdapter), not concrete scraping calls |
| **Explicit domain** | ✅ PASS | Product, PriceSnapshot, DiscountThreshold in domain, free of HTTP/SQL/HTML |
| **Clean code** | ✅ PASS | English naming, small functions, Pydantic for boundaries |
| **Strict typing** | ✅ PASS | Type hints throughout; Pydantic models at adapter boundaries |
| **Min testing per adapter** | ✅ PASS | 1 contract test for Liverpool adapter (parsing + normalization) in MVP |
| **Immutable snapshots** | ✅ PASS | PriceSnapshot append-only; never overwritten |
| **Idempotency** | ✅ PASS | Run overlap prevention via `status=in_progress` in Run table; stale-lock recovery: runs stuck `in_progress` > 2h auto-marked `failed` on next trigger |
| **Config outside code** | ✅ PASS | Thresholds, creds, categories in DB + .env (not hardcoded) |
| **Official APIs first** | ✅ PASS | No official read API available for Liverpool — scraping is the mandated fallback per constitution; respects robots.txt (Liverpool explicitly allows all agents) |
| **Rate limiting + retries** | ✅ PASS | HTTPX retry transport; per-platform rate limit tracking |
| **Simplicity first** | ✅ PASS | SQLite, single process, no queues/multi-instance |
| **No scope creep** | ✅ PASS | MVP = P1 + P2 + P4 only; P3 (Equivalence) deferred with Amazon/Keepa |

**Gate result**: ALL PASS — no violations to justify.

## Project Structure

### Documentation (this feature)

```text
specs/001-price-tracker/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
│   └── platform-adapter.md
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
src/hawkeye/
├── domain/                    # Pure business logic (no infrastructure imports)
│   ├── __init__.py
│   ├── models.py              # Product, PriceSnapshot, DiscountThreshold, Run, Category
│   └── services.py            # DiscountCalculator, OfferDetector, ThresholdResolver
├── application/               # Use cases + port definitions
│   ├── __init__.py
│   ├── ports.py               # PlatformAdapter (ABC), SnapshotRepository (ABC), ...
│   └── use_cases.py           # ExploreAndDetectDeals, ConfigurePlatform, GetOffers
├── adapters/                  # Infrastructure implementations
│   ├── __init__.py
│   ├── liverpool/
│   │   ├── __init__.py
│   │   ├── client.py          # Playwright scraper (category/search/PDP HTML) — no auth needed
│   │   └── normalizer.py      # Listing/product page HTML → domain NormalizedProduct (Pydantic)
│   ├── sql/
│   │   ├── __init__.py
│   │   ├── models.py          # SQLAlchemy ORM models
│   │   ├── repository.py      # Implements SnapshotRepository, ProductRepository
│   │   └── migrations/        # Alembic migrations
│   └── scheduler/
│       ├── __init__.py
│       └── run_once.py        # One-shot CLI entry point: explore all categories, save snapshots, exit
├── api/                       # FastAPI dashboard
│   ├── __init__.py
│   ├── app.py                 # FastAPI app factory
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── offers.py          # /api/offers, filtering
│   │   ├── products.py        # /api/products/{id}, history chart data
│   │   └── config.py          # /api/config, platform/category/threshold management
│   └── templates/
│       ├── base.html.j2
│       ├── dashboard.html.j2
│       └── product_detail.html.j2
└── config.py                   # .env loading, settings

tests/
├── unit/
│   └── test_discount_calculator.py
├── integration/
│   └── test_explore_pipeline.py
└── contract/
    └── test_liverpool_normalizer.py   # Constitution-required Liverpool adapter test

requirements.txt
alembic.ini
```

**Structure Decision**: Single project with hexagonal layers. `domain/` is pure, zero dependencies. `application/ports.py` defines abstract contracts. `adapters/` implement them. `api/` wires everything into a FastAPI dashboard. Tests mirror the structure. One-shot invocation model: Windows Task Scheduler calls `wsl.exe python -m hawkeye.run_once` daily; the process starts → explores → saves snapshots → exits. No persistent daemon. The dashboard is started on demand by the user (`python -m hawkeye.dashboard`).

**Backup strategy**: After each successful run, the SQLite file (`~/.hawkeye/hawkeye.db`) is copied to `~/.hawkeye/backups/hawkeye-{YYYY-MM-DD}.db` (rotation: keep last 30 backups). This is a one-line `shutil.copy2` call at the end of `run_once.py`. No cloud replication needed; the backup stays local.

**Stale run lock recovery**: If a run crashes mid-way and leaves `status=in_progress`, the next scheduled invocation checks for any `in_progress` run with `started_at` older than 2 hours and auto-marks it `failed` before starting a new run.

**Max historical price persistence**: `Product.max_historical_price` is stored as a field on the Product row and updated only when `current_price > max_historical_price`. Pruning (`DELETE FROM snapshot WHERE timestamp < NOW - INTERVAL '12 months'`) never touches this field. The value can only go up — a product never becomes a deal retroactively because its peak was pruned.

## Complexity Tracking

No violations to justify — all constitution gates pass.
