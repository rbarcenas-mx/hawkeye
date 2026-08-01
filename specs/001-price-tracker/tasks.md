# Tasks: Personal Price Tracker

**Input**: Design documents from `/specs/001-price-tracker/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/platform-adapter.md, quickstart.md

**Tests**: Mandatory per constitution: 1 contract test for the Mercado Libre adapter (parsing + normalization). Unit tests included for discount calculation and threshold resolution (complex business logic).

**Organization**: Tasks are grouped by user story. US3 (Equivalence) is deferred — requires a second platform, not in MVP scope. US4 is listed before US1 because configuration is a hard prerequisite for running explorations.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US4, US1, US2)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: `src/hawkeye/`, `tests/` at repository root
- Paths follow hexagonal structure per plan.md

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization, dependencies, and environment scaffolding

- [x] T001 Create project directory structure per plan.md: `src/hawkeye/domain/`, `src/hawkeye/application/`, `src/hawkeye/adapters/mercadolibre/`, `src/hawkeye/adapters/sql/`, `src/hawkeye/adapters/scheduler/`, `src/hawkeye/api/routes/`, `src/hawkeye/api/templates/`, `tests/unit/`, `tests/integration/`, `tests/contract/` — with `__init__.py` in each package
- [x] T002 [P] Create `requirements.txt` with pinned dependencies: fastapi, uvicorn[standard], sqlalchemy, alembic, httpx, pydantic, pydantic-settings, python-dotenv, keyring, jinja2, pytest, pytest-asyncio, httpx (test client)
- [x] T003 [P] Create `src/hawkeye/config.py`: load settings from `.env` via Pydantic `BaseSettings` (ML_CLIENT_ID, ML_CLIENT_SECRET, ML_SITE_ID=MLM, DB_PATH=~/.hawkeye/hawkeye.db, BACKUP_DIR=~/.hawkeye/backups, DEFAULT_THRESHOLD=20, DEFAULT_FREQUENCY_DAYS=1, LOG_LEVEL=INFO)
- [x] T004 [P] Create Alembic configuration: `alembic.ini` pointing to `src/hawkeye/adapters/sql/migrations/` and `alembic/env.py` wired to SQLAlchemy base metadata

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Domain models, DB schema, and core interfaces that ALL user stories depend on

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T005 [P] Define domain models (pure Python, no ORM imports) in `src/hawkeye/domain/models.py`: Platform (id, name, active, config_json), Category (id, platform_id, external_id, name, active), Product (id, platform_id, external_id, name, url, thumbnail_url, current_price, max_historical_price, first_seen, last_seen, active, metadata_json), PriceSnapshot (id, product_id, category_id, run_id, timestamp, price, official_reference_price, reference_type, reference_price_final, discount_percentage, is_deal, raw_json), DiscountThreshold (id, scope, platform_id, category_id, product_id, discount_percentage, created_at, active), Run (id, started_at, finished_at, status, errors_json, trigger)
- [x] T006 [P] Define Pydantic boundary models in `src/hawkeye/application/ports.py`: CategoryInfo (external_id, name), NormalizedProduct (external_id, platform, title, url, thumbnail_url, current_price, official_reference_price, currency) — plus AbstractMethod decorator patterns for PlatformAdapter
- [x] T007 Define PlatformAdapter ABC in `src/hawkeye/application/ports.py`: async `authenticate()`, `get_categories()` → List[CategoryInfo], `get_items(category_id, limit, offset)` → List[NormalizedProduct], `get_item_detail(external_id)` → NormalizedProduct | None, plus `platform_name` property
- [x] T008 Create SQLAlchemy ORM models in `src/hawkeye/adapters/sql/models.py`: mirror domain entities with table definitions, columns, ForeignKey constraints, UniqueConstraint on `(platform_id, external_id)` for Product, partial unique index `WHERE active=1` on DiscountThreshold `(scope, platform_id, category_id, product_id)`, and all indexes from data-model.md
- [x] T009 Generate initial Alembic migration `alembic revision --autogenerate -m ""initial_schema"` in `src/hawkeye/adapters/sql/migrations/` and verify `alembic upgrade head` creates the SQLite file at `~/.hawkeye/hawkeye.db`
- [x] T010 [P] Create `src/hawkeye/adapters/sql/database.py`: SQLAlchemy engine + session factory with WAL mode (`PRAGMA journal_mode=WAL`), foreign keys ON, connection to path from config
- [x] T011 Implement SQL repositories in `src/hawkeye/adapters/sql/repository.py`: ProductRepository (upsert_by_external_id, update_max_historical, find_by_id), SnapshotRepository (insert, find_by_product_id, find_by_product_id_date_range, find_deals_by_filters), RunRepository (create, mark_completed/partial/failed, find_in_progress, find_stale_locks), CategoryRepository (find_active_by_platform, upsert), ThresholdRepository (find_applicable_threshold — hierarchical resolution logic), PlatformRepository (find_active, upsert)
- [x] T012 [P] Create `src/hawkeye/adapters/sql/uow.py`: unit of work / transaction context manager wrapping a session, with property accessors for each repository
- [x] T013 Define use case interfaces / application services skeleton in `src/hawkeye/application/use_cases.py`: ExploreAndDetectDeals (receives PlatformAdapter + UoW), ConfigurePlatform, GetOffers, GetProductHistory, GetRunHistory — with constructor injection of dependencies
- [x] T014 Create FastAPI app factory in `src/hawkeye/api/app.py`: init app, mount Jinja2 templates from `src/hawkeye/api/templates/`, register routers placeholder, include CORS disabled (localhost only), startup event to wire dependencies (DB, adapters)

**Checkpoint**: Foundation ready — DB created, repositories operational, app boots. User story implementation can now begin.

---

## Phase 3: User Story 4 - Configure and Operate the System (Priority: P2)

**Goal**: User can configure platform credentials, select categories, set thresholds, force a manual run, and review run errors. This is a hard prerequisite for US1 (you can't run explorations without config).

**Why here despite P2**: The spec marks this P2 but states it's a prerequisite for P1. US4 is implemented before US1 so the system is configurable and runs can be triggered.

**Independent Test**: Configure one platform (Mercado Libre), select one category, set a global threshold, trigger a manual run, and verify the run record appears in run history with its status and any errors.

### Tests for User Story 4

- [ ] T015 [P] [US4] Contract test for ML adapter normalization in `tests/contract/test_ml_normalizer.py`: load a fixture ML search response (real JSON or representative mock), call MercadoLibreAdapter.get_items(), assert NormalizedProduct fields (external_id starts with MLM, title not empty, url is a valid link, current_price > 0, currency is MXN)

### Implementation for User Story 4

- [ ] T016 [P] [US4] Implement MercadoLibreAdapter.authenticate() in `src/hawkeye/adapters/mercadolibre/client.py`: OAuth2 client credentials flow via `POST /oauth/token` with HTTPX, store token in-memory, auto-refresh on expiry, load client_id/client_secret from config
- [ ] T017 [US4] Implement MercadoLibreAdapter.get_categories() in `src/hawkeye/adapters/mercadolibre/client.py`: `GET /sites/MLM/categories` → parse into List[CategoryInfo] with external_id + name — depends on T016
- [ ] T018 [P] [US4] Implement MercadoLibreAdapter.get_items() in `src/hawkeye/adapters/mercadolibre/client.py`: `GET /sites/MLM/search?category={id}&limit=50&offset=0` + `offset=50` for second page, return List[NormalizedProduct] — depends on T016
- [ ] T019 [P] [US4] Implement ML response normalizer in `src/hawkeye/adapters/mercadolibre/normalizer.py`: transform raw JSON search result → NormalizedProduct (extract id, title, permalink, thumbnail, price, original_price, currency_id), validate with Pydantic
- [ ] T020 [US4] Implement MercadoLibreAdapter.get_item_detail() in `src/hawkeye/adapters/mercadolibre/client.py`: `GET /items/{ITEM_ID}` → NormalizedProduct for single product lookup — depends on T016
- [ ] T021 [US4] Implement `ConfigurePlatform` use case in `src/hawkeye/application/use_cases.py`: save platform credentials (never expose on read), validate by calling adapter.authenticate(), persist active categories selected from get_categories() list
- [ ] T022 [P] [US4] Create config API routes in `src/hawkeye/api/routes/config.py`: `GET /api/config` (platforms, categories, thresholds — read-only, no credentials), `POST /api/config/platforms` (add/update platform), `POST /api/config/categories` (activate/deactivate categories for tracking), `POST /api/config/thresholds` (set/update threshold with scope+target), `GET /api/config/thresholds` (list active thresholds)
- [ ] T023 [US4] Create run trigger route in `src/hawkeye/api/routes/runs.py`: `POST /api/run` — call `RunRepository.find_in_progress()` and `find_stale_locks()` (centralized lock logic from T011), insert Run(status=in_progress), execute ExploreAndDetectDeals use case, update Run on completion; `GET /api/runs` — list past runs with status/errors/trigger. Both the API entry point (T023) and the CLI entry point (T031) MUST share the same lock/stale-recovery logic via RunRepository — do not duplicate the check.
- [ ] T024 [US4] Create config wizard pages (Jinja2) in `src/hawkeye/api/templates/`: `setup.html.j2` (first-time platform + categories + threshold form), `config.html.j2` (manage existing config), `runs.html.j2` (run history table with status badges and error tooltips)
- [ ] T053 [US4] Implement secrets adapter in `src/hawkeye/adapters/secrets.py`: abstraction that loads platform credentials — primary path: Windows Credential Manager via `keyring` lib (from WSL2), fallback path: `.env` file with restricted permissions outside repo (`~/.hawkeye/.env`). Expose `get_secret(key) -> str | None` interface. Wire into `src/hawkeye/config.py` and into MercadoLibreAdapter client init. Depends on T021 (ConfigurePlatform writes secrets via this adapter).

**Checkpoint**: System is configurable. User can add Mercado Libre creds (via Credential Manager or .env), pick categories, set thresholds, and trigger a manual run (which will run once US1 is implemented).

---

## Phase 4: User Story 1 - Detect Deals by Discount Threshold (Priority: P1) 🎯 MVP

**Goal**: System explores configured categories, captures price snapshots for up to 100 items each, computes discount percentages (official reference → historical max fallback), marks deals exceeding the applicable hierarchical threshold, and displays them in the dashboard with price, discount, and direct link.

**Independent Test**: Configure one platform with one category and a 20% threshold. Run exploration (simulated with test data or real ML API). Verify the dashboard shows only items where discount >= 20%, and items below threshold or without reference price are not listed as deals.

### Implementation for User Story 1

- [ ] T025 [P] [US1] Implement `DiscountCalculator` domain service in `src/hawkeye/domain/services.py`: compute discount percentage from (reference_price, current_price) → percentage or None if no reference; determine reference_type (`official` vs `historical_max`); enforce guard: first-sighting with no official ref → no discount computed
- [ ] T026 [P] [US1] Implement `ThresholdResolver` domain service in `src/hawkeye/domain/services.py`: hierarchical lookup — product → category → platform → global; return applicable threshold percentage or default; handle partial UNIQUE constraint tiebreaker (highest created_at)
- [ ] T027 [P] [US1] Implement `OfferDetector` domain service in `src/hawkeye/domain/services.py`: given a list of (snapshot, threshold), mark is_deal=True if discount_pct >= threshold, else False
- [ ] T028 [US1] Implement `ExploreAndDetectDeals` use case orchestrator in `src/hawkeye/application/use_cases.py`: for each active platform→category, call adapter.get_items() → normalize → for each product: upsert in ProductRepo, compute discount (official ref or max_historical), resolve threshold, detect deal, insert PriceSnapshot, update max_historical_price if higher → update Run with progress — depends on T025, T026, T027 + all foundational
- [ ] T029 [US1] Implement stale run lock recovery — centralize in `src/hawkeye/adapters/sql/repository.py` (RunRepository): before starting a new run via any entry point (API POST /api/run or CLI run_once.py), call `find_in_progress()` and `find_stale_locks()` (checks for `in_progress` run with `started_at` older than 2 hours → auto-mark as `failed`). This logic lives ONCE in RunRepository; both T023 and T031 call it — never duplicated.
- [ ] T030 [US1] Implement `GetOffers` use case in `src/hawkeye/application/use_cases.py`: query snapshots where is_deal=True, join Product/Category for name+url, apply optional filters (platform_id, category_id, date_from, date_to, min_discount), order by detection date desc, paginate
- [ ] T031 [US1] Create one-shot CLI entry point in `src/hawkeye/adapters/scheduler/run_once.py`: bootstrap config+DB+adapter, instantiate ExploreAndDetectDeals use case, execute, print summary (products seen, snapshots saved, deals detected, errors), exit. Callable via `python -m hawkeye.run_once` or `wsl.exe python -m hawkeye.run_once` from Task Scheduler.
- [ ] T032 [P] [US1] Create dashboard home page in `src/hawkeye/api/templates/dashboard.html.j2`: extends base.html.j2, renders deals list with columns (product name, platform, category, current price, reference price, discount %, detected date, direct link to ML). Empty state message when no deals found.
- [ ] T033 [US1] Create offers API route in `src/hawkeye/api/routes/offers.py`: `GET /api/offers?platform_id=&category_id=&date_from=&date_to=&min_discount=&limit=&offset=` → JSON array of deals with product name, url, prices, discount, timestamp
- [ ] T034 [US1] Wire `GET /` dashboard route in `src/hawkeye/api/routes/offers.py` or main router: server-render dashboard.html.j2 with initial deals data, support AJAX filtering via `/api/offers` from the frontend
- [ ] T035 [US1] Integrate manual run trigger (from T023) with ExploreAndDetectDeals: `POST /api/run` executes the full exploration pipeline and returns run_id; dashboard polls run status and refreshes deals list on completion
- [ ] T036 [US1] Add rate limiting and retry logic in `src/hawkeye/adapters/mercadolibre/client.py`: HTTPX retry transport with exponential backoff (1s, 2s, 4s, 8s), max 3 retries on 429/503, log each attempt
- [ ] T037 [US1] Add logging throughout exploration pipeline: run start/end with timing, per-category item counts, deals detected, errors per platform/category, no tokens or credentials in log output

**Checkpoint**: MVP core functional — user configures system, triggers run (manual or via Task Scheduler), sees deals on the dashboard filtered by platform/category/date/percentage.

---

## Phase 5: User Story 2 - View Price History (Priority: P2)

**Goal**: User opens the detail of any tracked product and sees a line chart showing price evolution over time, reconstructed from saved snapshots, including products that were never deals.

**Independent Test**: Run exploration 3 times with different simulated prices for the same product (e.g., 100, 90, 80). Open product detail and verify the chart shows all 3 points in chronological order, regardless of whether the item was a deal.

### Implementation for User Story 2

- [ ] T038 [P] [US2] Implement `GetProductHistory` use case in `src/hawkeye/application/use_cases.py`: given product_id, query all snapshots ordered by timestamp, return list of (date, price, is_deal, reference_type, discount_pct)
- [ ] T039 [US2] Create product history API route in `src/hawkeye/api/routes/products.py`: `GET /api/products/{id}/history` → JSON array of {date, price, is_deal, reference_type, discount_pct} ordered chronologically
- [ ] T040 [US2] Create product detail page in `src/hawkeye/api/templates/product_detail.html.j2`: extends base.html.j2, shows product name, platform, current price, max historical price, link to ML; embeds Chart.js line chart via `<canvas>` with dates on X-axis, prices on Y-axis, deal points highlighted; fallback message if product has no snapshots yet
- [ ] T041 [US2] Implement Chart.js frontend in `src/hawkeye/api/static/chart.js` (or inline in product_detail.html.j2): fetch `/api/products/{id}/history`, render line chart with MXN currency labels, tooltips showing price + date + "Deal"/"Not a deal", reference line for max historical price
- [ ] T042 [US2] Wire product detail route in `src/hawkeye/api/routes/products.py`: `GET /products/{id}` → server-render product_detail.html.j2 with product data, include snapshot JSON embedded for initial chart render (avoid second AJAX call)
- [ ] T043 [US2] Add "View details" link to each deal row in dashboard.html.j2 → navigates to `/products/{id}`

**Checkpoint**: Price history working — any tracked product has a detail page with interactive chart. Items that never qualified as deals still show their full history.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Operations, data lifecycle, validation, and hardening

- [ ] T044 [P] Implement automatic DB backup in `src/hawkeye/adapters/scheduler/run_once.py`: after a successful run, `shutil.copy2` the SQLite file to `~/.hawkeye/backups/hawkeye-{YYYY-MM-DD}.db`; rotate (keep last 30 backups, delete older)
- [ ] T045 [P] Implement automatic snapshot pruning in `src/hawkeye/adapters/scheduler/run_once.py`: at the end of each run, `DELETE FROM price_snapshot WHERE timestamp < date('now', '-12 months')` — note: never touches Product.max_historical_price
- [ ] T046 [P] Implement `GetProductDetail` use case in `src/hawkeye/application/use_cases.py` (if not already covered by T038): single product with current price, max historical, first seen date, last seen date, active status
- [ ] T047 Add AJAX filtering to dashboard: JavaScript in `src/hawkeye/api/static/dashboard.js` (or inline) → on filter change (platform/category/date/min_discount), call `/api/offers` and replace the deals table body without full page reload
- [ ] T048 [P] Create `src/hawkeye/api/templates/base.html.j2`: HTML5 boilerplate, navigation (Dashboard, Config, Run History), basic CSS for readability, Chart.js CDN script tag
- [ ] T049 [P] Create unit tests in `tests/unit/test_discount_calculator.py`: test discount with official reference, test discount with historical max, test no discount on first sighting (no reference available), test zero/negative discount edge case
- [ ] T050 [P] Create unit tests in `tests/unit/test_threshold_resolution.py`: test global threshold, test category overrides global, test product overrides category, test no override (falls to global)
- [ ] T051 Run quickstart.md validation scenarios: V1 (manual run smoke test), V2 (dashboard deals list), V3 (price history chart), V4 (threshold hierarchy), V5 (credential failure), V6 (idempotency), V7 (concurrent run prevention)
- [ ] T052 Create Windows Task Scheduler setup guide in README.md: PowerShell command per quickstart.md to register daily wake-and-run task at user-configured time
- [ ] T054 [P] Create integration test in `tests/integration/test_explore_pipeline.py`: end-to-end test using a mock MercadoLibreAdapter (or a recorded fixture) — trigger the full `ExploreAndDetectDeals` use case, verify snapshots are persisted, verify deals are correctly marked based on threshold, verify max_historical_price is updated, verify run status is set to completed. Covers the pipeline that plan.md references.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup (T001-T004) — BLOCKS all user stories
- **US4 - Config & Operate (Phase 3)**: Depends on Foundational — BLOCKS US1 (system must be configurable before explorations can run)
- **US1 - Detect Deals (Phase 4)**: Depends on US4 (config) + Foundational — 🎯 MVP deliverable
- **US2 - Price History (Phase 5)**: Depends on US1 (needs snapshot data from exploration runs); can start in parallel with US1's dashboard work if using mock data
- **Polish (Phase 6)**: Depends on US1 + US2 complete

### User Story Dependencies

- **US4 (P2)**: Can start after Foundational — No dependencies on other stories — **BLOCKS US1**
- **US1 (P1)**: Depends on US4 (config) + Foundational — No dependencies on US2
- **US2 (P2)**: Depends on US1 (exploration pipeline produces snapshots) — Can be implemented in parallel with US1 dashboard tasks if using test data
- **US3 (P3)**: DEFERRED — Requires a second platform (Amazon PA-API); not in MVP scope

### Within Each User Story

- Contract tests before adapter implementation (T015 before T016-T020)
- Adapter auth (T016) before data-fetching methods (T017, T018, T020)
- Domain services (T025-T027) before use case orchestrator (T028)
- Use cases before API routes (T030 before T033)
- Templates before route wiring (T032 before T034)

### Parallel Opportunities

- T002, T003, T004 can run in parallel (Setup)
- T005, T006 can run in parallel (Domain models + Pydantic)
- T016 completed, then T017 + T018 + T019 + T020 can run in parallel (ML adapter methods)
- T025, T026, T027 can run in parallel (domain services)
- T032, T033 can run in parallel (dashboard template + offers API)
- T044, T045, T049, T050 can run in parallel (Phase 6 independent tasks)
- US2 tasks (T038-T043) can start in parallel with US1 dashboard tasks (T032-T037) if using mock snapshot data

---

## Implementation Strategy

### MVP First (US4 + US1 only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL — blocks everything)
3. Complete Phase 3: US4 — Config & Operate
4. Complete Phase 4: US1 — Detect Deals 🎯
5. **STOP and VALIDATE**: Configure Mercado Libre, select categories, run exploration, verify deals appear on dashboard, verify items below threshold are excluded
6. This is a functional MVP: the user sees offers on their local dashboard

### Incremental Delivery

1. Setup + Foundational + US4 → system is configurable, can authenticate with ML, views categories
2. Add US1 → MVP! Dashboard shows deals, exploration works end-to-end
3. Add US2 → Product detail with price history chart, richer decision-making
4. Add Polish → Backups, pruning, filtering UX, Task Scheduler setup

### Single Developer Strategy

1. T001-T014 sequentially (Setup + Foundational) — ~1-2 sessions
2. T015-T024 (US4) — ML adapter + config — ~1-2 sessions
3. T025-T037 (US1) — Core exploration + deals dashboard — ~2-3 sessions
4. T038-T043 (US2) — Price history — ~1-2 sessions
5. T044-T052 (Polish) — ~1 session

---

## Parallel Example: User Story 1

```bash
# After T016 (ML auth) is done, launch in parallel:
Task: "Implement ML get_categories() in src/hawkeye/adapters/mercadolibre/client.py"
Task: "Implement ML get_items() in src/hawkeye/adapters/mercadolibre/client.py"
Task: "Implement ML response normalizer in src/hawkeye/adapters/mercadolibre/normalizer.py"

# After domain repos are done, launch domain services in parallel:
Task: "Implement DiscountCalculator in src/hawkeye/domain/services.py"
Task: "Implement ThresholdResolver in src/hawkeye/domain/services.py"
Task: "Implement OfferDetector in src/hawkeye/domain/services.py"

# After use cases done, launch dashboard + API in parallel:
Task: "Create dashboard home page in src/hawkeye/api/templates/dashboard.html.j2"
Task: "Create offers API route in src/hawkeye/api/routes/offers.py"
```
