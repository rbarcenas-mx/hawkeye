# Data Model: Personal Price Tracker

**Phase**: 1 — Design | **Date**: 2026-08-01

## Entity-Relationship Diagram

All entities live in the domain layer. SQLAlchemy ORM models in `adapters/sql/` are a persistence concern, not the domain.

```
┌──────────────┐       ┌──────────────┐       ┌──────────────────┐
│   Platform   │1─────*│   Category   │       │ DiscountThreshold │
│              │       │              │       │ (UMBRALCONFIG)    │
│ id (PK)      │       │ id (PK)      │       │                  │
│ name         │       │ platform_id  │       │ id (PK)          │
│ active       │       │ external_id  │       │ scope            │
│ config       │       │ name         │       │ platform_id (FK) │
└──────┬───────┘       │ active       │       │ category_id (FK) │
       │               └──────────────┘       │ product_id (FK)  │
       │                                      │ percentage       │
       │                                      │ active           │
       │                                      └──────────────────┘
       │
       │         ┌──────────────┐       ┌──────────────────┐
       └────────*│   Product    │1─────*│  PriceSnapshot   │
                 │              │       │                  │
                 │ id (PK)      │       │ id (PK)          │
                 │ platform_id  │       │ product_id (FK)  │
                 │ external_id  │       │ category_id (FK) │
                 │ name         │       │ run_id (FK)      │
                 │ url          │       │ timestamp        │
                 │ thumbnail_url│       │ price            │
                 │ current_price│       │ official_ref     │
                 │ max_historical│      │ ref_type         │
                 │ first_seen   │       │ ref_final        │
                 │ last_seen    │       │ discount_pct     │
                  │ active       │       │ is_deal          │
                  │ metadata     │       │ raw_data         │
                  └──────────────┘       └──────────────────┘
                                                 │
                                                 │ run_id
                                                 ▼
                                        ┌──────────────┐
                                        │     Run      │
                                        │              │
                                        │ id (PK)      │
                                        │ started_at   │
                                        │ finished_at  │
                                        │ status       │
                                        │ errors       │
                                        │ trigger      │
                                        └──────────────┘
```

> **Note**: `Equivalence` is deferred (requires a second platform; not applicable in the MVP). The model above includes only MVP-active entities.

## Entities

### Platform

Stores configuration for each e-commerce data source. Only Liverpool in the MVP (accessed via web scraping); extensible for Amazon/Keepa.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | INTEGER | PK, AUTOINCREMENT | Internal identifier |
| `name` | TEXT | UNIQUE, NOT NULL | `liverpool` (MVP); `amazon` (future, via Keepa) |
| `active` | BOOLEAN | NOT NULL, DEFAULT TRUE | Whether tracking is enabled |
| `config_json` | TEXT | NULLABLE | Platform-specific config (site, currency); credentials excluded |

### Category

A catalog division within a platform. The user selects categories to track from the list reported by the platform (Liverpool category pages `/tienda/{category}/catst{id}`).

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | INTEGER | PK, AUTOINCREMENT | Internal identifier |
| `platform_id` | INTEGER | FK → Platform.id, NOT NULL | Owning platform |
| `external_id` | TEXT | NOT NULL | Platform's ID for this category (e.g., `catst14457077`) |
| `name` | TEXT | NOT NULL | Human-readable name |
| `active` | BOOLEAN | NOT NULL, DEFAULT TRUE | Whether the user tracks this category |

Index: `(platform_id, external_id)` UNIQUE

### Product

An individual item detected on a platform. Identified stably by `(platform_id, external_id)`.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | INTEGER | PK, AUTOINCREMENT | Internal identifier |
| `platform_id` | INTEGER | FK → Platform.id, NOT NULL | Source platform |
| `external_id` | TEXT | NOT NULL | Platform's item ID (e.g., `1199018171`, the Liverpool SKU) |
| `name` | TEXT | NOT NULL | Product title |
| `url` | TEXT | NOT NULL | Direct permalink to the product |
| `thumbnail_url` | TEXT | NULLABLE | Main thumbnail image URL |
| `current_price` | REAL | NULLABLE | Last known price; NULL while the item has no published price (out of stock / first sighting with no price) |
| `max_historical_price` | REAL | NULLABLE | All-time highest price ever recorded; never decreases (persists after pruning); NULL until the item has had at least one priced snapshot |
| `target_resale_price` | REAL | NULLABLE | User-entered resale target; used only to display a projected margin, never in deal-detection logic |
| `first_seen` | DATETIME | NOT NULL | Timestamp of first snapshot |
| `last_seen` | DATETIME | NOT NULL | Timestamp of most recent snapshot |
| `active` | BOOLEAN | NOT NULL, DEFAULT TRUE | Whether still appearing in tracked categories |
| `metadata_json` | TEXT | NULLABLE | Extra platform data (availability, variants) |

Index: `(platform_id, external_id)` UNIQUE

> **Why `category_id` is NOT on Product**: A product can appear in the top 100 of multiple categories (e.g., a sneaker in both "Sports" and "Daily Deals"). The category context is recorded per snapshot in `PriceSnapshot.category_id`, providing an effective N:M relationship through time.

### PriceSnapshot

Immutable record of a product's price at a specific point in time. Append-only — never updated once inserted.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | INTEGER | PK, AUTOINCREMENT | Internal identifier |
| `product_id` | INTEGER | FK → Product.id, NOT NULL | Associated product |
| `category_id` | INTEGER | FK → Category.id, NOT NULL | Category this product was found in |
| `run_id` | INTEGER | FK → Run.id, NOT NULL | Run that captured this snapshot |
| `timestamp` | DATETIME | NOT NULL | When the price was captured |
| `price` | REAL | NULLABLE | Current price from the platform; NULL when the item has no published price or is out of stock |
| `official_reference_price` | REAL | NULLABLE | `originalPrice` (list price) from the page's `priceInfo`; NULL if unavailable |
| `reference_type` | TEXT | NULLABLE | `official` or `historical_max`; NULL when no reference exists (no price snapshot) |
| `reference_price_final` | REAL | NULLABLE | Price used for discount calculation; NULL when no reference available |
| `discount_percentage` | REAL | NULLABLE | Computed discount; NULL if no reference available |
| `is_deal`          | BOOLEAN     | NOT NULL, DEFAULT FALSE | TRUE if `discount_percentage` exceeds applicable threshold |
| `raw_data`         | TEXT        | NULLABLE | Raw page HTML (or the structured data extracted from it) for auditability |

Indexes: `(product_id, timestamp)`, `(category_id, timestamp)`, `(timestamp)`, `(is_deal)`, `(discount_percentage)`, `(run_id)`

**Uniqueness (idempotency)**: `UNIQUE(product_id, run_id, category_id)`. A product is captured at most once per run per category; retrying a run or re-seeing the same product in the same category cannot duplicate snapshot rows.

**Immutability rule**: Once written, a snapshot row is never modified. Corrections go into a new snapshot on the next run. This ensures the price history is auditable and reproducible.

### DiscountThreshold

Hierarchical threshold override. Resolution order: item → category → platform → global.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | INTEGER | PK, AUTOINCREMENT | Internal identifier |
| `scope` | TEXT | NOT NULL | `global`, `platform`, `category`, `product` |
| `platform_id` | INTEGER | FK → Platform.id, NULLABLE | Target platform (if scope = `platform`) |
| `category_id` | INTEGER | FK → Category.id, NULLABLE | Target category (if scope = `category`) |
| `product_id` | INTEGER | FK → Product.id, NULLABLE | Target product (if scope = `product`) |
| `discount_percentage` | REAL | NOT NULL | Minimum discount to trigger a deal |
| `created_at` | DATETIME | NOT NULL, DEFAULT CURRENT_TIMESTAMP | When this threshold was set |
| `active` | BOOLEAN | NOT NULL, DEFAULT TRUE | Whether this threshold is active |

**Uniqueness constraint**: `UNIQUE(scope, platform_id, category_id, product_id)` with partial index `WHERE active = 1`. Only one active threshold per scope+target combination. Creating a new threshold for the same target requires deactivating the previous one first.

**THRESHOLD RESOLUTION RULE**: For a given snapshot, find the most specific active threshold:
1. `scope=product` AND `product_id` matches
2. `scope=category` AND `category_id` matches
3. `scope=platform` AND `platform_id` matches
4. `scope=global` (always exists as default, e.g., 20%)

**Tiebreaker**: If multiple active thresholds match at the same specificity level (prevented by the uniqueness constraint above), the one with the most recent `created_at` (or highest `id`) wins. This is a defense-in-depth rule; the UNIQUE partial index makes this scenario impossible in normal operation.

### Run

Records a single exploration pass.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | INTEGER | PK, AUTOINCREMENT | Internal identifier |
| `started_at` | DATETIME | NOT NULL | Run start time |
| `finished_at` | DATETIME | NULLABLE | Run end time (NULL while in progress) |
| `status` | TEXT | NOT NULL | `in_progress`, `queued`, `completed`, `partial`, `failed` |
| `errors_json` | TEXT | NULLABLE | JSON array of per-category errors |
| `trigger` | TEXT | NOT NULL | `schedule` or `manual` |

## State Transitions

### Run Lifecycle

```
Trigger (schedule/manual)
        │
        ▼
  ┌────────────┐
  │in_progress │──── error per category ────►  ┌────────┐
  └─────┬──────┘                               │partial │
        │ all OK                               └────────┘
        ▼
  ┌───────────┐
  │ completed │
  └───────────┘

        timeout / crash
              │
              ▼
         ┌────────┐
         │ failed │
         └────────┘

Overlap attempt when in_progress exists:
  New trigger → insert queued → wait → run when active finishes

Stale lock recovery (crash mid-run):
  On next invocation, before starting a new run:
  1. Check for any run with status=in_progress AND started_at < NOW - 2 hours
  2. If found → auto-mark as status=failed with errors_json=["Run interrupted: exceeded 2-hour window without completion"]
  3. Then start the new run normally

  This prevents a crashed process from permanently blocking all future runs.
```

### Snapshot Discount Resolution

```
For each item seen:
  1. Parse raw listing/product page HTML → NormalizedProduct (Pydantic)
  2. Find or create Product by (platform_id, external_id)
  3. Determine reference price:
     a. If official_reference_price exists → use it (type=official)
     b. Else → use product.max_historical_price (type=historical_max)
     c. If neither (first time, no official ref) → snapshot without discount
  4. Compute discount_pct = (reference - current_price) / reference * 100
  5. Resolve threshold (item → category → platform → global)
  6. If discount_pct >= threshold → is_deal = TRUE
  7. Update product.max_historical_price IF current_price > existing max
```

## Validation Rules (from spec)

| Rule | Enforcement |
|------|------------|
| Immutable snapshots | Application layer: INSERT only, no UPDATE on PriceSnapshot |
| Non-decreasing max_historical | Application layer: `max_historical_price = MAX(existing, new_price)`; pruning never touches this field because it lives on Product, not Snapshot |
| No concurrent runs | DB check: SELECT * FROM run WHERE status='in_progress' AND started_at > NOW - INTERVAL '2 hours' before starting; if found → queued or rejected |
| Stale lock recovery | On invocation: any run with status='in_progress' AND started_at < NOW - INTERVAL '2 hours' is auto-marked failed before starting a new run |
| Pruning preserves max | DB job: DELETE FROM price_snapshot WHERE timestamp < NOW - INTERVAL '12 months' (operates on Snapshot table; Product.max_historical_price is never touched by pruning) |
| Credentials never in DB | Architecture: secrets in Credential Manager / .env; config_json excludes credentials |
| Category validated before save | Application: categories scraped from Liverpool category pages; user selects from valid list |
| Rate limit backoff | Adapter: HTTPX retry transport with exponential backoff (1s, 2s, 4s) |
