# HawkEye — Constitution

**Version**: 1.0.0

## Stack

Python as the primary language for the solution (backend, scrapers/connectors, scheduled jobs, and the dashboard API). SQLite as the initial database, with the option to migrate to Postgres if data volume justifies it, without changing the domain layer.

## Architecture

Hexagonal architecture (ports and adapters): the domain (entities and business rules) has no knowledge of infrastructure details. Each e-commerce platform is an adapter that implements a common port (e.g. `get_categories()`, `get_items(category)`, `normalize_product(...)`). Adding a new platform should not require touching the core.

Layer separation: ingestion/scraping, business logic (discount threshold calculation), persistence, and presentation (dashboard) are decoupled from each other.

SOLID, in particular: dependency inversion (the domain depends on interfaces/ports, not on concrete scraping or API implementations) and single responsibility (one service calculates the discount, another persists it, another sends notifications — they don't mix).

Explicit domain: entities such as `Product`, `PriceSnapshot`, `DiscountThreshold` live in the core of the system, free of infrastructure details (HTTP, HTML, SQL).

## Code quality

Clean code: descriptive names, small functions with a single purpose, no dead code, no comments explaining "what" instead of "why".

Strict typing: type hints used throughout the codebase, with data validation (e.g. Pydantic) at the system's boundaries, especially when normalizing raw data coming from each platform.

Consistent naming conventions: a single language (English) used throughout the code, no mixing.

Minimum mandatory testing: each platform adapter/connector must have at least one test validating the parsing and normalization of a product, to quickly catch when a platform changes its structure.

## Data handling

Price snapshots are immutable and append-only: a historical price is never overwritten, a new record is always added instead.

Idempotency: running the scraper or scheduled job twice in a row must not duplicate records or break the history.

## Configuration

All configuration (discount thresholds per level, credentials/API keys, categories to track) lives outside the code, in a config file or database — never hardcoded.

## Relationship with external platforms

Official APIs first, scraping when the API is inaccessible: prefer official/public APIs when they provide the required data. For Mercado Libre specifically, item and search data are not accessible through the public API for non-certified applications (verified: 403 PA_UNAUTHORIZED_RESULT_FROM_POLICIES on /sites/{id}/search and /items/{id} regardless of token type) — HTML scraping of public pages is the primary mechanism for that data. Category listing still uses the API since it remains open. Scraping must respect robots.txt, use conservative rate limiting, identify itself with an honest user-agent, and fail loudly (not silently) when the page structure changes. Mandatory rate limiting, error handling and retries, and logging for every run.

## Simplicity and scope

Simplicity first: while HawkEye remains a personal, single-instance project, simple solutions (SQLite, scripts/scheduled jobs) are preferred over complex infrastructure.

No scope creep: features like checkout, multi-user support, or advanced push notifications are not added without going through a new spec first.
