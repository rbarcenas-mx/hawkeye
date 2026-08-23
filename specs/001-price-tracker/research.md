# Research: Personal Price Tracker

**Phase**: 0 — Outline & Research | **Date**: 2026-08-01

## 1. Liverpool Data Access (HTML Scraping)

**Decision**: Liverpool (liverpool.com.mx) is the MVP platform, accessed via HTML scraping with a real browser (Playwright). No authentication, OAuth, or tokens are needed — pages render without login. Plain `httpx` is insufficient because prices are not present in the unrendered HTML (SPA/Next.js).

### What Was Verified in Practice (2026-08-01/02, Playwright from residential IP)

| Page | Auth | Result |
|------|------|--------|
| `https://www.liverpool.com.mx/robots.txt` | n/a | 200 — `Allow: /` for all UAs incl. GPTBot, ClaudeBot; no restrictions |
| `/tienda/home` | none | 200 OK; SPA renders products on demand |
| `/tienda/{category}/catst{id}` (category, e.g. `pantallas/catst14457077`) | none | 200 OK, no captcha/login; ~54 product cards with brand, title, current price + list price |
| `/tienda?s={query}` (search) | none | 200 OK; prices in rendered DOM |
| `/tienda/pdp/{slug}/{id}` (product detail) | none | 200 OK; title + embedded structured JSON `priceInfo` |
| `sitemap/sitemap.xml` (index) | n/a | 200 OK (Akamai CDN) |
| `sitemap/1pdp.xml` … `sitemap/pdps-1.xml` | n/a | 403/404 behind Akamai Bot Manager — sitemaps of product URLs not reliably served |

**Implication for rendering**: prices appear only after client-side rendering, so a real browser via **Playwright** is required to fetch category/search/product pages and read the rendered DOM. The product detail page embeds a structured JSON block — `priceInfo: {originalPrice, promoPrice, price}` plus `discountLabel`, SKU, and category data — which is a parsing target as reliable as an API response.

**Sponsored vs organic**: category result cards include sponsored ("Patrocinado") items mixed with organic ones. The normalizer MUST identify and flag/exclude them, since sponsored placements are paid advertising, not the organic relevance ranking FR-004 refers to.

### Pages Required

| Purpose | Source | Notes |
|---------|--------|-------|
| Categories list | `/tienda/home` + `/categorias` navigation, `/tienda/{category}/catst{id}` URLs | Category landing pages render subcategories; category ids are `catst{id}` |
| Items by category | `/tienda/{category}/catst{id}` (Playwright) | Rendered grid of product cards; paginate to reach 100 organic items |
| Item detail | `/tienda/pdp/{slug}/{id}` (Playwright) | `priceInfo` JSON: `originalPrice`, `promoPrice`, `price`, `discountLabel` |

### Authentication

- **None required.** Liverpool's pages render without login (verified 200 OK on category, search, and PDP pages).
- No OAuth, no access tokens, no credentials — the secrets/credentials layer becomes unnecessary for the MVP data path.

**Rationale**: Liverpool has no public catalog/price read API, but its public pages are explicitly open to automation (robots.txt allows all agents) and render complete product data without authentication. This is why Mercado Libre and Amazon were not chosen: ML's item/search API is blocked for non-certified apps and its unauthenticated scraping is behind a login wall (`/gz/account-verification`); Amazon's official APIs require unattainable sales volume and direct scraping carries legal/account risk.

**Alternatives considered (why not Mercado Libre / Amazon)**:
- **Mercado Libre API** — rejected: `GET /sites/MLM/categories` needs OAuth, but `GET /sites/MLM/search` and `GET /items/{id}` return 403 `PA_UNAUTHORIZED_RESULT_FROM_POLICIES` regardless of token type for non-certified apps
- **Mercado Libre scraping** — rejected: listing (`listado.mercadolibre.com.mx`) and detail (`articulo.mercadolibre.com.mx`) pages redirect unauthenticated traffic to `/gz/account-verification`, a login wall (verified with Playwright, residential IP, warmed cookies); authenticated scraping deferred due to account-risk
- **Amazon PA-API / Creators API** — rejected: requires an Associates account with qualifying sales (PA-API discontinued 2026-05-15; Creators API needs 10 qualifying sales in 30 days); incompatible with a personal project
- **Amazon direct scraping** — rejected: sophisticated anti-bot, ToS explicitly prohibits scraping, documented legal action against scrapers
- **Keepa API** — deferred: legitimate licensed source for Amazon history, pending confirmation of cost/quota fit

### Rate Limiting, Resilience & Politeness (constitution-mandated)

- Respect `robots.txt` (Liverpool explicitly permits all agents)
- Conservative rate limiting: a few requests per minute with random jitter; no bursts across categories
- Honest, non-default user-agent identifying the tool (e.g. `hawkeye-price-tracker/0.1 (+personal use)`); no impersonation of browsers
- **Fail loudly**: if the rendered DOM structure does not match the expected selectors (or the `priceInfo` JSON is missing), raise a typed error instead of returning an empty list — the constitution requires flagging a page-structure change, not silently producing no data
- Exponential backoff on transient failures; log each request (no credentials in logs)

### Response Normalization

Each parsed listing/product page must be normalized to a domain `NormalizedProduct` via Pydantic (extracted data, not raw API JSON):

```python
class NormalizedProduct(BaseModel):
    external_id: str          # Liverpool SKU (e.g., "1199018171")
    platform: str             # "liverpool"
    title: str
    url: str                  # /tienda/pdp/{slug}/{id}
    thumbnail_url: str | None
    current_price: float      # promoPrice (or price when no promo)
    original_price: float | None  # originalPrice (list price), may be null
    currency: str             # "MXN"
    is_sponsored: bool        # "Patrocinado" placements; excluded from tracked top-N
```

If `original_price` is null, no official reference exists → discount falls back to historical maximum.

**Rationale**: Pydantic validation catches structural changes in the parsed page, failing fast at the boundary instead of corrupting downstream logic — exactly what the constitution requires.

## 2. Scheduler: One-Shot CLI + Windows Task Scheduler + WSL2

**Decision**: No internal scheduler daemon. The daily exploration is a one-shot CLI invocation: `python -m hawkeye.run_once`. Windows Task Scheduler triggers it externally via `wsl.exe`. The process starts → explores all categories → saves snapshots → prunes old data → exits. No persistent Python process stays alive between runs.

### How It Works

1. Windows Task Scheduler is configured to:
   - Wake the machine from sleep at the scheduled time (e.g., 03:00 AM)
   - Run: `wsl.exe -d <distro> -- python -m hawkeye.run_once`
   - Allow machine to return to sleep after completion
   - If machine is fully off, run on next wake (Windows handles this natively)
2. The Python process boots, connects to SQLite, scrapes Liverpool category pages via Playwright, iterates over active categories, saves snapshots, prunes records > 12 months, copies the DB backup, and exits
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
| Migrations | Alembic auto-generation | Schema evolves with future platforms (Amazon/Keepa deferred) |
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
| Secrets | (Not needed for the MVP data path — Liverpool requires no credentials.) Reserved for future sources: Windows Credential Manager (via `keyring` lib from WSL2) or `.env` file |
| App config | SQLite `configuration` table + `discount_threshold` table | Categories to track, thresholds, frequency, notification prefs |

**Rationale**: Constitution requires "all configuration outside the code." App config lives in the DB, which is already the system of record for entities — avoids another config format (YAML/TOML). The MVP platform (Liverpool) needs no secrets; the secrets layer remains reserved for future platforms (Keepa token, etc.).

**Alternatives considered**:
- Everything in .env — secrets + app config mixed; hard to manage 20+ category entries in a flat file
- YAML config file — two config sources (file + DB) to keep in sync; DB-only is simpler
- All in SQLite including secrets — violates security constraint (credentials in a plain SQLite file)

## 7. Future Platforms (Extensibility)

The hexagonal architecture is designed for adding platforms without touching core:

1. New platform → new package under `adapters/<platform>/` implementing `PlatformAdapter`
2. Register in adapter registry (a simple dict or entry point)
3. No changes to `domain/`, `application/`, or `api/` needed

Amazon (via Keepa API, deferred) follows this pattern: `adapters/amazon/client.py` + `adapters/amazon/normalizer.py`. The Equivalence entity (also deferred) connects products across the registered adapters.

## 8. Deal Validation Sources (Resale Use Case)

The resale purpose (buy low, resell) means the store's own `originalPrice` cannot be trusted: Liverpool inflates its reference price to simulate a discount (verified on product 38: HP 14-hc0250la shown at "44.5% off" against a $19,829 reference while the real market price is $10k-$13k). Deal detection must therefore compare against an independent market baseline.

### Evaluated Sources

| Source | Price history | Covers Liverpool | Cost | Verdict |
|---|---|---|---|---|
| Keepa API | Yes (solid, ~7B products) | No — Amazon only (incl. Amazon MX, domain 11) | From €49/mo (20 tok/min, no free tier) | Good Amazon-market proxy, not the store's own price history |
| PromoDescuentos | No official API | Indirectly (community posts Liverpool deals) | Free | Curated deal feed, useful as a signal source |
| HawkEye own history | Yes (built-in `max_historical_price`) | Yes | $0 | The real store price history, accumulated over time |

### PromoDescuentos RSS (verified 2026-08-22)

- Public feed: `https://www.promodescuentos.com/rss/todas` (~30 deals per fetch), no auth required.
- Each `<item>` carries: `<pepper:merchant name="Amazon" price="$699"/>`, `<category>`, `<title>`, `<description>`, `<link>`, `<pubDate>`, `<guid>`, and `<media:thumbnail>`.
- Merchants observed: Amazon, Walmart, Mercado Libre, Costco, Sam's Club, Home Depot, Coppel, AliExpress, and more.
- **Limitation:** the feed provides only the deal price — no original price and no discount %. It also carries no store-internal SKU and no link to the merchant product page. Cross-referencing a deal to a specific HawkEye product would require scraping the deal page on promodescuentos.com.
- **Useful signal:** the deal `<title>` usually embeds the product model/identifier — e.g. "OMRON ... 7156T", "HP AI 14-hc0250la" — which can serve as a search key to match the product across other stores (Liverpool, Amazon, etc.). This is not guaranteed for every deal (some titles are generic, e.g. "Guitarra electrica Schecter a gran precio"), but when present it is a practical join key.
- **Adoption rule (decided 2026-08-22):** only persist a PromoDescuentos deal if a SKU/model can be extracted from the title; drop deals without one, since there is no way to cross-check them against other stores. This keeps the curated-deal history meaningful — every stored snapshot is joinable to a real product. (Design note: a naive model-keyword extractor over the title is enough for the MVP; see the phased plan below.)

### Recommendation (phased)

1. **Now — own history is the baseline:** run `run_once` daily so HawkEye accumulates a real Liverpool price history; define "real deal" as price below a percentage of the store's own historical low/median, independent of `originalPrice`.
2. **Soon — PromoDescuentos as a curated signal:** add a `promodescuentos` adapter over the RSS feed (httpx, no Playwright) to store snapshots of curated deals (platform=`promodescuentos`, merchant in metadata). This gives a community-validated "good price" history at zero cost. Deferred: scraping each deal page to recover the merchant SKU for cross-platform equivalence.
3. **Later — Keepa for Amazon validation:** only if the Amazon resale channel justifies the €49/mo subscription. It provides a strong independent Amazon baseline (AMZ/third-party new price history) to cross-check Amazon deals; it cannot validate Liverpool prices.
