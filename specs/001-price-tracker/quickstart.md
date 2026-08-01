# Quickstart: Personal Price Tracker

**Phase**: 1 — Validation Guide | **Date**: 2026-08-01

## Prerequisites

- Windows 10/11 with WSL2 enabled and a Linux distribution installed
- Python 3.11+ (in WSL2)
- Git (in WSL2)
- A Mercado Libre developer account with a registered application (for `client_id` / `client_secret`)

## Setup

```bash
# 1. Clone the repository (inside WSL2)
git clone <repo-url> hawkeye
cd hawkeye

# 2. Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure credentials
# Option A: Windows Credential Manager (via keyring)
python -m hawkeye.config set-credentials --platform mercadolibre
# Prompts for: client_id, client_secret → stored in Credential Manager

# Option B: .env file (outside repo)
echo "ML_CLIENT_ID=your_client_id" >> ~/.hawkeye/.env
echo "ML_CLIENT_SECRET=your_client_secret" >> ~/.hawkeye/.env

# 5. Initialize the database
python -m hawkeye db init
# Creates ~/.hawkeye/hawkeye.db with schema (Alembic migrations)

# 6. Configure categories to track
python -m hawkeye config add-platform --name mercadolibre
python -m hawkeye config fetch-categories
# Shows available ML categories; user picks which to track
python -m hawkeye config track-category --id MLM1051  # Example: "Electrónicos"
```

## Validation Scenarios

### V1: Manual Run — Smoke Test

**Goal**: Verify the system can authenticate with Mercado Libre, fetch items from a tracked category, and save snapshots.

```bash
# Trigger a manual run
python -m hawkeye run now
```

**Expected output**:
```
[2026-08-01 03:00:00] INFO  Run #1 started (manual)
[2026-08-01 03:00:01] INFO  [mercadolibre] Authenticated
[2026-08-01 03:00:03] INFO  [mercadolibre/MLM1051] Fetched 50 items (page 1)
[2026-08-01 03:00:05] INFO  [mercadolibre/MLM1051] Fetched 50 items (page 2)
[2026-08-01 03:00:07] INFO  Run #1 completed: 100 snapshots, 95 products, 3 deals detected
```

**Check the DB**:
```bash
python -m hawkeye db stats
# Shows: products count, snapshots count, last run timestamp
```

### V2: Dashboard — Deals List

**Goal**: Verify the dashboard shows only deals that exceed the threshold.

```bash
# Start the dashboard (localhost only)
python -m hawkeye dashboard
# Open http://localhost:8000 in browser
```

**Expected behavior**:
1. Dashboard loads and shows a list of deals (if any) or an empty state message
2. Each deal shows: product name, current price, reference price, discount %, detection date, and a link to Mercado Libre
3. Products below the threshold do NOT appear in the deals list

**Test with filters**:
```bash
# API filter test (no browser needed)
curl "http://localhost:8000/api/offers?platform=mercadolibre&min_discount=25&limit=10"
# Returns JSON array of deals with discount >= 25%
```

### V3: Price History Chart

**Goal**: Verify the chart shows correct price evolution after multiple runs.

**Setup** (simulate multiple runs):
```bash
# Run #1: price at $100
python -m hawkeye run now   # (needs items with price data)

# Run #2: simulate price change (normally, real prices change over days)
# For validation, manually insert a different price in a second run
python -m hawkeye run now

# Navigate to product detail
# http://localhost:8000/products/1
```

**Expected behavior**:
1. Product detail page shows a line chart with all captured price points in chronological order
2. Price axis labeled in the product's currency (e.g., MXN)
3. Deals marked with a distinct color on the chart
4. Discount reference type clearly labeled ("vs. official" or "vs. historical max")

**API check**:
```bash
curl "http://localhost:8000/api/products/1/history"
# Returns JSON array of {date, price, is_deal, reference_type} ordered by date
```

### V4: Threshold Hierarchy

**Goal**: Verify per-category thresholds override global thresholds correctly.

```bash
# Set global threshold to 15%
python -m hawkeye config set-threshold --scope global --value 15

# Set category-specific threshold to 25%
python -m hawkeye config set-threshold --scope category --category-id 1 --value 25

# Run exploration
python -m hawkeye run now
```

**Expected behavior**:
- Items in category #1 with 20% discount → NOT marked as deals (25% threshold wins)
- Items in other categories with 20% discount → marked as deals (15% global threshold)
- Dashboard reflects this correctly

### V5: Credential Failure Recovery

**Goal**: Verify the system handles invalid credentials gracefully.

```bash
# Temporarily invalidate credentials
# (edit .env to add a bad client_secret or revoke the token from ML dashboard)

python -m hawkeye run now
```

**Expected output**:
```
[2026-08-01 03:00:00] ERROR [mercadolibre] Authentication failed: invalid_client
[2026-08-01 03:00:00] INFO  Run #5 failed
```

**Dashboard check**:
```bash
curl "http://localhost:8000/api/runs"
# Shows the failed run with platform=`mercadolibre` and the error message
```

### V6: Idempotency — No Duplicate Snapshots

**Goal**: Verify running the same exploration twice in a row doesn't duplicate records.

```bash
python -m hawkeye run now   # Run #N
# Note the product and snapshot counts

python -m hawkeye run now   # Run #N+1
# Product count should stay the same; snapshots should increase
# No duplicate product rows (verified by (platform_id, external_id) UNIQUE)
```

### V7: Concurrent Run Prevention

**Goal**: Verify the system prevents overlapping runs.

```bash
# In terminal 1: start a slow/blocked run
python -m hawkeye run now --simulate-slow  # hypothetical flag for testing

# In terminal 2: trigger another run immediately
python -m hawkeye run now

# Terminal 2 should output:
# "Run already in progress (Run #N, started at ...). Queued."
```

## Automated Tests (Constitution Minimum)

```bash
# Run all tests
pytest tests/ -v

# Run only the ML adapter contract test (constitution requirement)
pytest tests/contract/test_ml_normalizer.py -v

# Run discount calculation unit tests
pytest tests/unit/test_discount_calculator.py -v
```

**Expected test output**:
```
tests/contract/test_ml_normalizer.py::test_normalizes_ml_search_result PASSED
tests/contract/test_ml_normalizer.py::test_normalizes_item_without_reference_price PASSED
tests/unit/test_discount_calculator.py::test_discount_with_official_reference PASSED
tests/unit/test_discount_calculator.py::test_discount_with_historical_max PASSED
tests/unit/test_discount_calculator.py::test_no_discount_on_first_sighting PASSED
tests/unit/test_threshold_resolution.py::test_category_threshold_overrides_global PASSED
tests/unit/test_threshold_resolution.py::test_product_threshold_overrides_category PASSED
```

## Windows Task Scheduler Setup

```powershell
# From PowerShell (Admin):
$action = New-ScheduledTaskAction -Execute "wsl.exe" -Argument "-d Ubuntu -- python -m hawkeye run scheduled"
$trigger = New-ScheduledTaskTrigger -Daily -At 3am
$settings = New-ScheduledTaskSettingsSet -WakeToRun -AllowStartIfOnBatteries
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask -TaskName "HawkEye Daily Run" -Action $action -Trigger $trigger -Settings $settings -Principal $principal
```
