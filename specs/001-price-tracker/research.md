# Research: Personal Price Tracker

**Phase**: 0 — Outline & Research | **Date**: 2026-08-01

## 1. Mercado Libre API Integration

**Decision**: Use Mercado Libre's public REST API directly with HTTPX (async client). No wrapper library needed — the API is well-documented and the required endpoints are straightforward.

### Endpoints Required

| Purpose | Endpoint | Notes |
|---------|----------|-------|
| OAuth token | `POST /oauth/token` | Client credentials grant; requires `client_id` + `client_secret` from a registered ML app |
| Categories list | `GET /sites/MLM/categories` | Returns all top-level categories for Mexico site |
| Category detail | `GET /categories/{CATEGORY_ID}` | Category name, children, and metadata |
| Items by category | `GET /sites/MLM/search?category={CATEGORY_ID}&limit=50&offset=0` | Paginated; max 50 per page, 2 pages for 100 items |
| Item detail | `GET /items/{ITEM_ID}` | Price, original_price, title, permalink, thumbnail, currency |
| Item description | `GET /items/{ITEM_ID}/description` | Optional: richer product info (not required for MVP) |

### Authentication Flow

1. User registers an app at `developers.mercadolibre.com` to get `APP_ID` + `client_secret`
2. System obtains an initial access token via the authorization code flow (redirect URI on localhost) or client credentials
3. Token is stored securely (Windows Credential Manager / .env)
4. Automatic refresh when token expires (refresh_token grant)
5. Tokens are never committed to version control

**Rationale**: The public API is free for personal use with generous rate limits (~100 req/min for authenticated apps). No API key fees. Standard OAuth 2.0, well-documented.

**Alternatives considered**:
- `mercadolibre` PyPI wrapper — adds dependency indirection; the API surface needed is small (5 endpoints); direct HTTPX is simpler and avoids wrapper breaking on API changes
- Scraping — rejected by constitution (official APIs preferred)

### Rate Limiting & Resilience

- ML API permits ~100 requests/minute for authenticated users (varies per endpoint)
- With 20 categories × 3 requests each (search × 2 pages + maybe item details) = ~60 requests/min peak; well within limits
- Implement: exponential backoff (1s → 2s → 4s → 8s) on 429/503 responses, max 3 retries
- Log every request/response for debugging (no tokens/credentials in logs)

### Response Normalization

Each raw ML item response must be normalized to a domain `NormalizedProduct` via Pydantic:

```python
class NormalizedProduct(BaseModel):
    external_id: str          # ML item_id (e.g., "MLM1234567890")
    platform: str             # "mercadolibre"
    title: str
    url: str                  # permalink
    thumbnail_url: str | None
    current_price: float
    original_price: float | None  # "original_price" field, may be null
    currency: str             # "MXN", "USD", etc.
```

If `original_price` is null, no official reference exists → discount falls back to historical maximum.

**Rationale**: Pydantic validation catches structural changes in the ML API response, failing fast at the boundary instead of corrupting downstream logic — exactly what the constitution requires.

## 2. Scheduler: One-Shot CLI + Windows Task Scheduler + WSL2

**Decision**: No internal scheduler daemon. The daily exploration is a one-shot CLI invocation: `python -m hawkeye.run_once`. Windows Task Scheduler triggers it externally via `wsl.exe`. The process starts → explores all categories → saves snapshots → prunes old data → exits. No persistent Python process stays alive between runs.

### How It Works

1. Windows Task Scheduler is configured to:
   - Wake the machine from sleep at the scheduled time (e.g., 03:00 AM)
   - Run: `wsl.exe -d <distro> -- python -m hawkeye.run_once`
   - Allow machine to return to sleep after completion
   - If machine is fully off, run on next wake (Windows handles this natively)
2. The Python process boots, connects to SQLite, authenticates with Mercado Libre, iterates over active categories, saves snapshots, prunes records > 12 months, copies the DB backup, and exits
3. The 24h gap between runs is sufficient for a personal tracker; no need for 6-hour intervals

**Rationale**: A one-shot process avoids a persistent daemon that chews battery. The scheduler is external (Windows native), not internal (APScheduler). This keeps the Python process ephemeral — it only exists during the daily run window (~1–5 minutes). No background process management, no daemon restart logic, no WSL2 staying alive 24/7.

**Alternatives considered**:
- APScheduler daemon — would require a Python process alive 24/7 inside WSL2, wasting battery and complicating the start/stop lifecycle; rejected because the spec explicitly chose one-shot invocation
- Cron inside WSL2 — WSL2 cron requires WSL to be running continuously; same battery problem
- Windows Service — overkill for a daily job run by one user

### Run Overlap Prevention

Even with daily scheduling, a manual "Run now" from the dashboard could overlap with the scheduled run. Protection:
- `Run` table has `status` column with `in_progress` state
- On job start: check for existing `status=in_progress` — if found, insert a new row with `status=queued` and exit
- On job finish: set `status=completed/partial/failed`, then check for `queued` runs and trigger the next one

### Stale Run Lock Recovery

If the process crashes mid-run (notebook sleeps, WSL2 killed, OOM), the `in_progress` run is never unmarked, which would block all future runs. Recovery:
- On the next invocation, before starting a new run, the system checks for any run with `status=in_progress` AND `started_at` older than 2 hours
- If found, it auto-marks that run as `status=failed` with an error note: "Run interrupted — did not complete within time window"
- Then the new run starts normally

**Rationale**: 2 hours is far longer than any normal exploration (~5 minutes for 20 categories). A run stuck longer than that was definitely interrupted. This is a guard, not a timer — the actual exploration can take as long as it needs as long as it's under 2 hours.

## 3. SQLite + SQLAlchemy Best Practices

**Decision**: SQLite with WAL journal mode, single-writer process. SQLAlchemy ORM for schema definition and queries. Alembic for migrations.

### Key Choices

| Aspect | Decision | Rationale |
|--------|----------|-----------|
| Journal mode | WAL (Write-Ahead Logging) | Concurrent reads (dashboard) while writer (run) operates; default in recent SQLite |
| Single writer | Guaranteed by overlap prevention (FR-016) | No distributed locking needed; simplifies model |
| Connection pooling | Disabled (single connection per process) | SQLite is embedded; pool adds unnecessary overhead |
| Foreign keys | Enabled (`PRAGMA foreign_keys = ON`) | Data integrity between Product ↔ Snapshot, etc. |
| Migrations | Alembic auto-generation | Schema evolves with future platforms (Amazon deferred) |
| File location | `~/.hawkeye/hawkeye.db` (outside repo) | Constitution: config/data outside code |
| Backup strategy | Automatic: `shutil.copy2` after each successful run, rotating last 30 daily backups in `~/.hawkeye/backups/` | Simple, zero-dependency; protects against disk failure, accidental deletion, and DB corruption |

**Rationale**: SQLite is the constitution-mandated initial database. WAL mode allows the dashboard to read snapshot data while a run is not in progress (and since runs are serial, there's never a write/write conflict). The migration path to PostgreSQL is preserved by using SQLAlchemy abstracts and avoiding raw SQL.

### Historical Maximum & Pruning Interaction

**Decision**: `Product.max_historical_price` is a persistent field on the Product row, updated only when a new snapshot's price exceeds it. The automatic pruning job (`DELETE FROM snapshot WHERE timestamp < NOW - INTERVAL '12 months'`) operates exclusively on the Snapshot table and never reads or writes `max_historical_price`. This guarantees:

- The maximum can only increase over time, never decrease due to pruning
- A product will never retroactively become a "deal" because its peak-price snapshot was deleted
- The pruning job is a simple, single `DELETE` with a `WHERE` clause — no joins, no subqueries, no recalculation

**Rationale**: Storing the maximum as a derived field on Product (rather than computing it from snapshots on every discount calculation) avoids a full table scan on every product during a run. The trade-off is a slight denormalization (max is redundant with snapshot data), but the immutability-after-pruning guarantee makes it safe: once a price is recorded, the system "remembers" it was once that high, even if the raw evidence is pruned.

**Alternatives considered**:
- Recompute max from remaining snapshots — would cause the "retroactive deal" problem and a potentially expensive query per product per run
- Never prune — violates the 12-month retention window decided in spec; would cause unbounded storage growth
- Store max in a separate table — adds complexity with no benefit over a column on Product

**Alternatives considered**:
- aiosqlite with SQLAlchemy — async adds complexity with no benefit since runs are single-threaded; Sync SQLAlchemy is simpler
- PostgreSQL from day one — adds operational overhead for a single-user local tool; violates "simplicity first"

## 4. FastAPI Local Dashboard

**Decision**: FastAPI + Uvicorn serving on `localhost:8000`. Jinja2 templates with Chart.js for price history visualization. No JavaScript framework — server-rendered HTML with vanilla JS for interactive chart.

### Architecture

- FastAPI serves both a REST JSON API (for AJAX filtering) and server-rendered HTML pages (for initial load)
- Routes:
  - `GET /` → dashboard HTML (server-rendered, list of offers)
  - `GET /api/offers?platform=&category=&date_from=&date_to=&min_discount=` → JSON filtered offers
  - `GET /products/{id}` → product detail HTML with price chart
  - `GET /api/products/{id}/history` → JSON array of snapshots for Chart.js
  - `GET /api/config` → current config (platforms, categories, thresholds)
  - `POST /api/config/platforms` → configure platform credentials
  - `POST /api/run` → trigger manual run
  - `GET /api/runs` → run history with errors

**Rationale**: FastAPI is fast, well-documented, brings Pydantic by default, and serves both API + HTML from one process. No SPA framework keeps the stack minimal (constitution: simplicity). Server-rendered HTML avoids a Node.js build step.

**Alternatives considered**:
- Flask + Chart.js — works but FastAPI has native Pydantic validation and async support for HTTPX
- React/Vue SPA — adds a separate build chain, Node.js dependency; overkill for personal dashboard
- Streamlit/Gradio — faster to prototype but less flexible for a structured dashboard with custom filtering

### Local-Only Enforcement

- Uvicorn listens on `127.0.0.1:8000` only (no `0.0.0.0` binding)
- No authentication middleware (trusted localhost assumption per FR-017)
- Credentials never sent to the frontend; config routes only accept credentials on POST (write), never return them on GET

## 5. Chart.js for Price History

**Decision**: Chart.js (CDN or bundled static file) rendering line charts from JSON snapshot data. No server-side chart generation needed.

### Integration

1. Product detail page includes `<canvas id="price-chart">` and Chart.js script
2. Page loads `/api/products/{id}/history` → `GET` returns JSON: `[{"date": "...", "price": 1234.5, "is_deal": true}, ...]`
3. Vanilla JS fetches the data and renders a line chart with:
   - X axis: chronological dates
   - Y axis: price in local currency (MXN)
   - Deal points highlighted in a different color
   - Reference line for the all-time historical maximum

**Rationale**: Chart.js handles the single chart type needed (line chart) without a heavy framework. 500 data points render in <1s. No server-side image generation — keeps the dashboard stateless and fast.

**Alternatives considered**:
- Plotly — more features than needed, larger JS bundle
- Matplotlib server-side → PNG image — adds server rendering overhead, loses interactivity (tooltips, zoom)
- D3.js — extremely flexible but high learning curve and verbosity for a single chart type

## 6. Configuration & Credential Storage

**Decision**: Two-tier configuration storage:

| Tier | Location | Content |
|------|----------|---------|
| Secrets | Windows Credential Manager (via `keyring` lib from WSL2) or `.env` file | ML `client_id`, `client_secret`, OAuth tokens |
| App config | SQLite `configuration` table + `discount_threshold` table | Categories to track, thresholds, frequency, notification prefs |

**Rationale**: Constitution requires "all configuration outside the code." Secrets follow the spec's clarification (Credential Manager → .env fallback). App config lives in the DB, which is already the system of record for entities — avoids another config format (YAML/TOML).

**Alternatives considered**:
- Everything in .env — secrets + app config mixed; hard to manage 20+ category entries in a flat file
- YAML config file — two config sources (file + DB) to keep in sync; DB-only is simpler
- All in SQLite including secrets — violates security constraint (credentials in a plain SQLite file)

## 7. Future Platforms (Extensibility)

The hexagonal architecture is designed for adding platforms without touching core:

1. New platform → new package under `adapters/<platform>/` implementing `PlatformAdapter`
2. Register in adapter registry (a simple dict or entry point)
3. No changes to `domain/`, `application/`, or `api/` needed

Amazon PA-API (deferred) follows this pattern: `adapters/amazon/client.py` + `adapters/amazon/normalizer.py`. The Equivalence entity (also deferred) connects products across the registered adapters.
