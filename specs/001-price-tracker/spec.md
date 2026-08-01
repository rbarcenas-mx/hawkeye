# Feature Specification: Personal Price Tracker

**Feature Branch**: `001-price-tracker`

**Created**: 2026-07-31

**Status**: Draft

**Input**: User description: Personal price tracking system like Keepa, for private use, that explores Amazon and Mercado Libre categories, detects deals by a configurable discount threshold, and keeps a price history with a local dashboard.

## Clarifications

### Session 2026-07-31

- Q: What official access do you have to Amazon so the system can read its catalog: an approved Associates account (PA-API) or none? → A: There is no Associates account; the MVP tracks only Mercado Libre and Amazon is deferred.
- Q: How do you prefer the system to store the Mercado Libre credentials and access token? → A: Managed cloud secret store (no keyring on serverless); never in code or the repository. (Supersedes the earlier OS-keyring decision.)
- Q: On which operating system will the system run day to day (where runs are scheduled and the local dashboard is opened)? → A: Cloud, on GCP (Cloud Run Jobs + Cloud Scheduler): near-zero cost with full Python support, SQLite persisted between runs. (Supersedes the earlier local-Linux decision.)
- Q: What do you want to happen with the price history long term: keep everything without limit or prune old snapshots? → A: Automatic pruning of old snapshots (e.g. > 12 months); the historical maximum is computed over the retained history.

### Session 2026-08-01

- Q: Where will the system run day to day now that "no dedicated local machine" is being reconsidered? → A: Locally, on the user's own notebook via WSL2, with Docker containers where needed. No cloud infrastructure. (Supersedes the earlier "Cloud, on GCP" decision.)
- Q: How is the daily run triggered if the notebook is not left powered on continuously? → A: Windows Task Scheduler wakes the machine from sleep at a planned time once a day and invokes the WSL2 container via wsl.exe; the machine can return to sleep afterward. If a scheduled run is missed (machine fully off), the task runs as soon as possible on next wake, and the gap is accepted rather than backfilled. (Supersedes the earlier "every 6 hours" default frequency; new default is once daily.)
- Q: How are platform credentials stored now that there is no cloud secret store? → A: Locally, using the OS-level secure storage available through Windows (Credential Manager, accessed from WSL2) or a .env file with restricted filesystem permissions outside the repository; never committed to version control. (Supersedes the earlier "managed cloud secret store" decision.)
- Q: How is the SQLite persistence and concurrency risk from the Cloud Run approach affected? → A: Resolved by construction — the database is a single local file on disk, written by a single process during the scheduled run; the dashboard is started on demand by the user and is not a concurrently-writing process. No shared network filesystem, no distributed locking needed.
- Q: Is the dashboard reachable when the notebook is off or asleep? → A: No. The dashboard is only available while the user has explicitly started it on their own machine; this is acceptable for a single-user, personal-use system and removes the need for any network-facing access control.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Detect deals by discount threshold (Priority: P1)

A single user configures the system with their platforms, categories and discount threshold. The system periodically explores the configured categories, computes the discount percentage of each item and shows on the dashboard only those that exceed the threshold, with their price, discount and direct link to the product.

**Why this priority**: It is the core functionality that generates value: the user learns about relevant deals without manually checking stores. Without it the product does not exist.

**Independent Test**: It can be fully tested by configuring a platform with one category and one threshold, running the exploration, and verifying that the dashboard shows only the items whose discount exceeds the threshold.

**Acceptance Scenarios**:

1. **Given** the user configured a platform, a category and a 20% threshold, **When** the exploration runs and there are items with 15% and 30% discount, **Then** only the 30% item appears on the dashboard.
2. **Given** an item whose discount was computed against the historical maximum (not the official price), **When** it appears in the deals list, **Then** the dashboard explicitly states that the discount is relative to the historical maximum.
3. **Given** an item with no reference price and no history (first time seen), **When** the exploration runs, **Then** the item is recorded but not shown as a deal, and its detail indicates that the discount could not be computed.

---

### User Story 2 - View price history (Priority: P2)

The user opens the detail of any tracked item and sees the evolution of its price over time in a line chart, reconstructed from the snapshots saved on each run.

**Why this priority**: It lets the user decide whether the current price is really good and anticipate patterns (e.g. deal seasons). It depends on the history accumulated by deal detection, so it comes after P1.

**Independent Test**: It can be tested by running the exploration several times with simulated price changes and verifying that the detail chart reflects every captured price point.

**Acceptance Scenarios**:

1. **Given** an item explored in 3 runs with prices 100, 90 and 80, **When** the user opens its detail, **Then** the chart shows the 3 points in chronological order.
2. **Given** an item that does not exceed the deal threshold, **When** the user opens its detail, **Then** the history chart is shown all the same (snapshots are saved regardless of the threshold).
3. **Given** the user filters deals by a date range, **When** navigating to the detail of an item in that range, **Then** the chart keeps the item's full history, not just the filtered range.

---

### User Story 3 - Compare the same product across platforms (Priority: P3)

The user links equivalent products between Amazon and Mercado Libre (accepting an automatic suggestion by name match or creating the link manually) and, once linked, sees in the detail the current price comparison between both platforms.

**Why this priority**: It adds differentiating value (compare where it is cheaper to buy), but it is expendable for the MVP: deal detection and history already cover the main case. It is deferred together with Amazon: it needs data from a second platform, out of MVP scope.

**Independent Test**: It can be tested in isolation with a manual link: the user associates two products and verifies that each detail shows the price comparison with its equivalent.

**Acceptance Scenarios**:

1. **Given** the system detects two products with very similar names on different platforms, **When** the user enters the links section, **Then** the system proposes the pair as a suggestion pending confirmation.
2. **Given** a pending suggestion, **When** the user confirms it, **Then** the pair becomes linked and both details show the price comparison.
3. **Given** two products that the user knows are equivalent but the system did not suggest, **When** the user links them manually from the dashboard, **Then** the link is recorded and the comparison is shown the same as with a confirmed suggestion.

---

### User Story 4 - Configure and operate the system (Priority: P2)

The user performs the initial configuration (credentials, fixed categories per platform, thresholds) through a wizard, and can then force a manual run and review the last run's errors when something fails.

**Why this priority**: Without clear configuration and the ability to diagnose failures, the system cannot operate autonomously. It is a prerequisite for P1 to work reliably.

**Independent Test**: It can be tested with a minimal configuration (one platform, one category, global threshold) followed by a manual run, verifying that the run's status and errors are recorded and visible.

**Acceptance Scenarios**:

1. **Given** a user with valid credentials for a platform, **When** they configure the platform and select categories from the available list, **Then** the categories are registered as active for tracking.
2. **Given** the user defines a global threshold of 15% and one of 25% for a specific category, **When** an item in that category has 20% discount, **Then** it is evaluated with the most specific threshold (25%) and not shown as a deal.
3. **Given** a run failed due to invalid credentials, **When** the user opens the run history, **Then** they see the failed status, the affected platform and the error to fix it.
4. **Given** the system is configured, **When** the user presses "Run now", **Then** a full exploration is launched and the results appear on the dashboard when it finishes.

### Edge Cases

- Item with no published price or out of stock: the snapshot is recorded without a price and it is not evaluated as a deal.
- Category removed or inaccessible on the platform: the run records it as a partial error and the rest of the categories continue.
- Product that stops appearing in the top 100 of its category: its history is kept and not deleted.
- History pruning: automatic pruning removes only snapshots older than 12 months; it does not remove products, current prices or history within the retention window. The historical maximum price persists in the Product record after pruning and can only go up — a product will never retroactively become a deal because its peak-price snapshot was deleted.
- Platform temporarily down or rate limit reached: the run retries with a wait and records the failure without losing other platforms' data.
- Overlapping runs (the previous one still running): the system prevents concurrent runs and records the request to run when the current one finishes.
- A run interrupted mid-way (timeout or crash): the run is marked failed/partial and the next scheduled run resumes; writes are idempotent so no duplicate records or broken history are left behind.
- Scheduled run missed because the machine was fully powered off (not just asleep) at the planned time: the task runs as soon as possible on the next wake; the system does not attempt to backfill the missed day, and the gap is visible in the run history.
- First exploration of an item with no official reference price: no discount is computed until there is history.
- Invalid or expired credentials: the system stops exploring that platform, notifies on the dashboard and keeps the existing history.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST allow the user to configure at least one e-commerce platform (Mercado Libre in the MVP) with the platform's own credentials; the design MUST plan for adding more platforms in the future.
- **FR-002**: The system MUST allow the user to define a fixed list of categories to track per platform, selected from the available categories reported by each platform.
- **FR-003**: The system MUST run periodic automatic explorations with a user-configurable frequency.
- **FR-004**: The system MUST fetch, on each exploration and for each active category, up to the first 100 items in the order the platform considers relevant.
- **FR-005**: The system MUST save a price snapshot for every item seen on each run, regardless of whether it exceeds a discount threshold.
- **FR-006**: The system MUST compute the discount percentage using the platform's official reference price when available; otherwise it MUST use the highest historical price recorded by the system, and MUST indicate in the UI which reference was used.
- **FR-007**: The system MUST allow configuring discount thresholds with hierarchical resolution: global, per platform, per category and per specific item, where the most specific defined level takes priority.
- **FR-008**: The system MUST mark as a deal every snapshot whose discount percentage exceeds the applicable threshold, and MUST show it in the dashboard deals list.
- **FR-009**: The system MUST allow listing and filtering deals by platform, category, detection date range and minimum discount percentage.
- **FR-010**: The system MUST show, in each item's detail, a chart with its price evolution over time based on the saved snapshots.
- **FR-011**: (Deferred — requires a second platform; not applicable in the MVP) The system MUST generate equivalence suggestions between products from different platforms by name match, and MUST require manual user confirmation before considering two products linked.
- **FR-012**: (Deferred — requires a second platform; not applicable in the MVP) The system MUST allow the user to manually link two equivalent products without needing an automatic suggestion.
- **FR-013**: The system MUST allow the user to force a manual exploration run from the dashboard.
- **FR-014**: The system MUST respect each platform's usage limits (rate limits), retry transient failures and log errors per platform and category.
- **FR-015**: The system MUST keep an item's price history even when it stops appearing in its category's explorations.
- **FR-016**: The system MUST prevent concurrent exploration runs.
- **FR-017**: The dashboard MUST run locally on the user's own machine and MUST NOT be exposed to any network; this satisfies owner-only access without requiring authentication or a multi-user access model.

### Key Entities *(include if feature involves data)*

- **Platform**: E-commerce provider (Mercado Libre in the MVP; Amazon stays out of the MVP because it requires an Associates account). Configured with credentials and an active/inactive status.
- **Category**: Catalog division of a platform (e.g. Electronics, Sports). Referenced by its external identifier on the platform and marked active/inactive for tracking.
- **Product**: Individual item detected on a platform, identified stably within that platform. Holds name, link, current price and known historical maximum price.
- **Price snapshot**: Immutable record of a product's price on a specific run, including the reference used for the discount, the computed percentage and whether it constituted a deal.
- **Discount threshold**: Minimum percentage rule applicable at a level (global, platform, category or item).
- **Equivalence**: (Deferred — requires a second platform; not applicable in the MVP) Relationship between two equivalent products from different platforms, with a status (suggested, confirmed, rejected) and an origin (automatic or manual).
- **Run**: Record of an exploration pass with dates, status (completed, partial, failed), errors and trigger type (scheduled or manual).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The system completes at least 5 consecutive automatic runs without critical failures or credential exposure.
- **SC-002**: The system captures snapshots of at least 500 real items during a week, with reconstructable history for all seen items.
- **SC-003**: The user gets the deals list filtered by platform, category and date range in under 5 seconds.
- **SC-004**: The user detects at least one real deal that exceeds the configured threshold and can open the direct link to the product.
- **SC-005**: The history chart correctly shows the price evolution of an item since its first detection, including items that were never a deal.
- **SC-006**: The cross-platform comparison is completed without ambiguous steps, either by confirming an automatic suggestion or through manual linking. (Deferred: validated when a second platform is integrated, after the MVP.)
- **SC-007**: On items without an official reference price, the system shows the discount relative to the historical maximum and clearly identifies it in the UI.

## Assumptions

- The system is for personal use, single user, running entirely on the user's own notebook. No cloud infrastructure is used.
- The system runs via WSL2 on Windows, using Docker containers where needed. It is not left running continuously: Windows Task Scheduler wakes the machine from sleep at a planned time once a day and invokes the run through wsl.exe; the machine can return to sleep afterward. If a scheduled run is missed because the machine was fully powered off, the task runs as soon as possible on the next wake; missed days are accepted as gaps in history rather than backfilled.
- The SQLite database is a single local file on disk. It is written by a single process during the scheduled run; the dashboard is started on demand by the user on the same machine and does not write concurrently, so there is no shared network filesystem or distributed locking involved.
- The MVP tracks only Mercado Libre, using its official/public API. Amazon stays out of the MVP: its official API requires an approved Associates account that is not available; HTML scraping is not used as the primary mechanism.
- The "first 100 items" correspond to the order the platform reports as relevant (ranking/best-sellers) at the time of the query.
- The default global threshold is 20% discount and the default frequency is once daily, at a user-configured time; both are configurable.
- The discount is computed over the price published by the platform on each snapshot.
- The historical maximum used as reference is the all-time highest price ever recorded by the system for each product (stored in the Product record). This value is never lowered by pruning: even when snapshots older than 12 months are removed, the maximum persists in the Product record and can only be raised by new, higher prices.
- Per-item threshold overrides are referenced by the product's stable internal identifier.
- New deal notification is a summary visible when opening the dashboard. Email is optional and outside the MVP's critical scope.
- Each platform's credentials are stored locally using OS-level secure storage (Windows Credential Manager, accessed from WSL2) or a .env file with restricted filesystem permissions outside the repository; never committed to version control.
- The dashboard is only reachable while the user has explicitly started it on their own machine; it is not exposed to any network, which is what satisfies the "restricted to owner" requirement without needing authentication.
- Out of MVP scope: Amazon (requires an Associates account; deferred), other platforms (Liverpool, Adidas, Nike, Vans, Timberland, Sam's Club), multi-user, automatic checkout, push/Telegram/WhatsApp notifications, and fuzzy matching without human confirmation.
