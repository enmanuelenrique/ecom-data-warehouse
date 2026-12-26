# B2B E-Commerce Data Warehouse

## 1. Project Overview

This local B2B e-commerce pipeline combines three sources in DuckDB.

- A PostgreSQL database containing B2B business entities and transactions.
- Web server logs in Apache combined format.
- A marketing lead spreadsheet.

The [architecture and data model](docs/architecture.md) explain incremental
loads, company history, reconciliation and recovery. Six SQL reports export
to local CSV files.

### First run

Follow sections 3 and 4.1 to install prerequisites and configure a local password.
Create the `data/` directory with `mkdir -p data` and place the complete
workbook supplied for the assessment at `data/Toptal Logs 2026 Marketing Leads.xlsx`.
The private workbook is excluded from Git. Run these commands in order.

```bash
make setup && make up && make init-source && make init-warehouse
make test
make generate-b2b && make load-b2b
make generate-weblogs && make load-weblogs
make load-marketing && make reports
```

### Short demo

1. Show the architecture diagram and explain why PostgreSQL handles transactions
   while DuckDB runs local analytics.
2. On a fresh initial load, run `make generate-changes` once. An existing
   change batch is skipped. Run `make load-b2b FAIL_AFTER=companies` to
   deliberately stop after the company commit. See section 4.10.
3. Run `make load-b2b` twice. Show recovery, then zero business writes on
   replay. Compare eligible units and both monetary totals across runs.
   Run `make load-marketing` to refresh company matches.
4. Show the first weblog load counts and rerun `make load-weblogs`. The
   500,000 input lines reconcile to 482,500 events, 10,000 duplicates and
   7,500 rejects. Completed files should report zero new rows.
5. Run `make reports REPORT=3` and show `data/reports/03_monthly_gross_sales.csv`.
   Explain why missing months appear as zero and cancelled orders are excluded.
   Close with the single-writer limitation. Keep credentials and lead data off screen.

## 2. Technology Stack

| Technology | Purpose | Rationale |
|---|---|---|
| Python 3.12 | ETL orchestration | Runs locally with libraries for all three sources |
| PostgreSQL 17 | Transactional source | Supports relational constraints and transactional updates |
| DuckDB | Analytical warehouse | Runs columnar SQL queries without a separate server |
| Docker Compose | Infrastructure | Reproduces the PostgreSQL configuration locally |
| uv | Dependency management | Locks Python dependencies for repeatable installations |
| psycopg | PostgreSQL connectivity | Provides a Python interface to PostgreSQL |
| Faker | Synthetic data generation | Supports seeded generation of realistic test data |
| openpyxl | Spreadsheet ingestion | Reads Excel workbooks directly |
| pytest | Automated testing | Provides isolated fixtures for integration tests |
| GNU Make | Command interface | Groups setup and testing commands into named targets |

## 3. Prerequisites

Install Git, Docker Engine or Docker Desktop with Docker Compose v2, uv and GNU Make.
Start Docker before running the infrastructure commands. uv can install Python 3.12
automatically using the project's Python version pin.

The infrastructure has been tested on Ubuntu 22.04 under WSL2 with Docker Desktop integration.

```bash
git --version
docker --version
docker compose version
uv --version
make --version
```

## 4. Local Environment Setup

Run all commands from the repository root.

### 4.1. Configure environment variables

On first setup, create a local configuration file if you don't already have one.

```bash
cp -n .env.example .env
```

Replace the `POSTGRES_PASSWORD` placeholder in `.env` with a local password
before starting PostgreSQL. Git ignores `.env`.

### 4.2. Initialize the environment

```bash
make setup
```

This synchronizes the Python virtual environment with `uv.lock`, creates
`data/` and opens the configured DuckDB file, creating it if needed.

### 4.3. Start PostgreSQL

```bash
make up
```

Compose starts PostgreSQL in the background and waits for its health check to pass.

### 4.4. Verify infrastructure status

```bash
make status
```

Check that the PostgreSQL service reports `healthy`.

### 4.5. Initialize the source and warehouse

```bash
make init-source
make init-warehouse
```

The first command applies the ordered scripts in [sql/source](sql/source/) in one transaction
and creates the ten tables in the [B2B source model](docs/source_model.md).
Rerunning preserves existing tables and data. Changes to existing definitions
require separate migrations.

The second command applies [DuckDB DDL](sql/warehouse/) in one transaction.
It creates empty schemas and tables without extracting data. Use the Python
warehouse connection helper to access the file as catalog `analytics`, avoiding
ambiguity between the filename and the `warehouse` schema.

### 4.6. Run automated tests

```bash
make test
```

### 4.7. Generate the B2B source

Obtain the assessment workbook from the screener and place it at
`data/Toptal Logs 2026 Marketing Leads.xlsx`. Keep it local. The company
generator uses selected [marketing references](docs/marketing_data_profile.md)
to link the two sources. Use the same workbook and default seed (42) throughout.

Run once against empty source tables after `make init-source`.

```bash
make generate-b2b
```

| Stage | Default data |
|---|---|
| companies | 2,000 companies including 100 suppliers |
| customers | 20,000 customers, 25,000 relationships and 5,000 platform users |
| products | 1,000 products, 3,000 supplier offers and 50,000 catalog listings |
| orders | 50,000 orders with 1–5 lines each, July 2025 through December 22, 2026 UTC |

Each stage commits separately and refuses populated targets. If a stage fails,
correct the cause and run that stage and each remaining stage in table order.
For example, if products failed after customers succeeded, resume with

```bash
uv run --locked --env-file .env python generators/b2b.py --stage products
uv run --locked --env-file .env python generators/b2b.py --stage orders
```

### 4.8. Load the B2B warehouse

Run `make load-b2b` after generation. The loader reads a repeatable-read
PostgreSQL snapshot in batches of 5,000. It loads the eight reference countries,
company history, Type 1 customers, products and suppliers, then order headers
and sales lines. Each entity commits separately with its checkpoint. On failure,
rerun the same command to resume. The latest raw and staged batches replace
the previous extracts. Warehouse targets retain earlier loads.

The first run extracts companies through the PostgreSQL clock cutoff. Subsequent
runs start five minutes before the previous successful cutoff. This handles
short commit delays. Older backdated changes or longer transactions can be
missed. Writers must advance updated_at on every business change.

DuckDB retains the latest batch in raw.companies and staging.companies.
Rejected rows retain source and run references in quarantine.rejected_records.
The step commits these records, SCD2 versions, metrics and checkpoint together.
A changed company closes its current version and starts another at updated_at.
The first known version also starts at updated_at. Earlier history is unknown.
The updated count represents changed companies, and rows_written counts new
versions, excluding the physical updates that close prior versions.

Orders use the company version effective at purchase. For orders predating the
first snapshot, the earliest known version is an approximation. Sales lines
capture both unit prices. Join fact_orders by order_id for status and destination.
Header changes also trigger line extraction. Supplier changes include updates
to the parent company.

The final step compares eligible line count, units, gross sales and supplier
revenue for confirmed, shipped and delivered orders. It scans both complete
datasets and fails on a mismatch. Earlier stage commits remain durable.
Missing references are quarantined. After correcting the dependency, explicitly
advance the dependent source row's updated_at and rerun the load. Automatic
retry of quarantined rows is pending.

### 4.9. Preview incremental changes

`make preview-changes` simulates one batch of new companies and orders,
customer and company updates, product deactivations, price changes and
cancellations. It rolls back business data. Identity sequences can advance.

**Only after the initial warehouse load**, run `make generate-changes` to
commit that batch to PostgreSQL. The generator skips the batch if all reserved
company keys exist and stops on partial overlap. This check assumes those
keys belong exclusively to the demonstration batch.

### 4.10. Demonstrate failure and recovery

Start with the initial load from section 4.8. Apply the one-time change batch
only if it has not already been committed. Run these commands separately.

```bash
make generate-changes
make load-b2b FAIL_AFTER=companies
```

The second command deliberately exits with an error after countries and
companies succeed. Inspect the latest run in DuckDB before restarting.

```sql
SELECT r.status AS run_status, r.error_type, s.step_name, s.status AS step_status,
       s.inserted, s.updated, s.unchanged, s.marker
FROM audit.runs r JOIN audit.steps s USING (run_id)
WHERE r.run_id = (SELECT run_id FROM audit.runs WHERE pipeline = 'b2b'
                  ORDER BY started_at DESC LIMIT 1)
ORDER BY s.started_at;
```

Run `make load-b2b` once to recover and again to verify zero business writes.
The company checkpoint survives. Later entities use their earlier checkpoints.
Overlap can cause rereads. Identical versions are counted as unchanged.
Compare eligible totals printed on both successful runs. The flag simulates
an exception between steps. A hard process kill can leave running audit rows.
Repeating the demo on an already changed source exercises the failure path
without creating a new change batch.

### 4.11. Generate and load weblogs

Keep PostgreSQL running. Generate platform users and run `make load-b2b` first.
The generator selects active usernames from active companies in a stable order.
The loader reads all usernames to resolve historical events.

```bash
make generate-weblogs RECORDS=500000 SEED=42
make load-weblogs BATCH_SIZE=25000
make load-weblogs
```

The generator writes two immutable UTF-8 files under `data/weblogs/` and refuses
to overwrite them. For another dataset, pass the same fresh `WEBLOG_DIR` to
both targets. All files loaded into one warehouse share the event key space.
To demonstrate incremental arrival, run the following commands **instead of**
the first `make load-weblogs` on a fresh warehouse.

```bash
uv run --locked --env-file .env python -m toptal_de.weblogs data/weblogs/001_initial.log
uv run --locked --env-file .env python -m toptal_de.weblogs data/weblogs/002_incremental.log
```

**Event rules.** The [SQL parser](sql/transformations/weblogs.sql) reads Apache
combined lines, converts timestamps with offsets to UTC and resolves the company
version at event time using the same earliest-version fallback as orders.
Anonymous requests (`-`) have null username and company key. Filter on
`username IS NOT NULL` for authenticated reports. The username mapping assumes
stable account ownership. The device classifier checks bots first, then tablets,
mobile clients, other Android tablets and desktops. Unrecognized agents remain
in an unknown category.

The synthetic networks 10.10.0.0/16 through 10.80.0.0/16 use second octets
10, 20, 30, 40, 50, 60, 70 and 80 for AR, BR, US, CL, UY, MX, CO and PY
respectively. This maps request geography independently of company location.
A production deployment would need maintained IP geolocation data.

**Recovery and quality.** Each batch commits facts, rejects, metrics and its
last line number together. The checkpoint key is the file SHA-256 digest.
Rerun the load after interruption. File arrival drives ingestion, so November
events arriving with December traffic are retained. The fact key hashes the
full line without its line ending. Identical requests within one second can
collapse. An upstream request ID would remove this ambiguity.

Malformed lines, invalid dates, unmapped IPs and unresolved identities go to
quarantine with original line, file digest, filename, line number and reason.
Unresolved identities are flagged for retry. Replaying a completed file skips
them. After correcting the mapping, submit affected lines as a separate repair
file with a distinct digest and review the original quarantine entries manually.

**Local benchmark.** With 4,734 eligible usernames, seed 42 and 25,000-line
batches, generation took 2.862 s, loading both files took 7.800 s and replay
took 0.321 s. The temporary warehouse contained company history before loading.

| Outcome | Lines |
|---|---:|
| Authenticated facts | 457,500 |
| Anonymous facts | 25,000 |
| Duplicate valid lines | 10,000 |
| Malformed lines | 5,000 |
| Invalid timestamps | 2,500 |
| Total input | 500,000 |

The 482,500 unique facts include 15,000 late events. Replay added no facts.
Fingerprinting still reads file bytes, and resuming skips committed lines
sequentially. At larger volumes, use immutable object manifests with byte
offsets, partitioned columnar storage and coordinated parallel ingestion to
address file scanning, deduplication and single-writer limits.

### 4.12. Load marketing leads

Run `make load-b2b` first to populate company history and country codes.
Use the complete workbook at `data/Toptal Logs 2026 Marketing Leads.xlsx`.
**A changed snapshot removes leads that are absent or rejected in the new export.**
Keep the workbook and DuckDB file local.

```bash
make load-marketing
```

The loader skips an unchanged workbook unless the company history, country
codes or reporting date change. Rerun after loading new companies to resolve
pending references. To select a different UTC reporting date, run
`uv run --locked --env-file .env python -m toptal_de.marketing --as-of YYYY-MM-DD`.
The default is 2026-12-22.

Exact duplicates count separately. Three rules quarantine leads with missing
or conflicting IDs, malformed email addresses, or invalid creation dates
(including ambiguous and future dates). Corrections are recorded by field in
`audit.marketing_corrections`. Campaign conversion divides validated conversions
by all accepted leads, including pending and invalid conversions in the
denominator. See the [marketing profile](docs/marketing_data_profile.md)
for mappings, assumptions and observed counts.

### 4.13. Export analytical reports

After loading all three sources, run these from the repository root.

```bash
make reports
make reports REPORT=3 AS_OF=2026-12-22
```

The [runner](src/toptal_de/reports.py) previews up to five rows per query and
overwrites the selected UTF-8 CSVs under the ignored `data/reports/` directory.
Omit REPORT for all six. AS_OF defaults to today's UTC date and only sets the
inclusive end of the order windows in reports 3 and 6. All reports use the
latest loaded statuses. Changing AS_OF cannot reconstruct earlier statuses.

The [SQL queries](sql/reports/) count confirmed, shipped and delivered orders
as eligible. Amounts are in USD.

| REPORT | Definition |
|---|---|
| 1 | Rank devices by authenticated requests, including bots and unknown devices. Distinct users can appear in multiple categories. |
| 2 | Select the country with most authenticated requests, breaking ties by country code. Rank eligible sales shipped there by units, breaking ties by product ID. The geographic match does not attribute purchases to individual sessions. |
| 3 | Sum quantity times captured selling price for 11 prior calendar months and the current partial month. Empty months show zero. |
| 4 | Group quantity times captured supplier price by order month and supplier across all loaded history. |
| 5 | Divide validated conversions by all accepted leads in each campaign using the marketing snapshot cutoff. |
| 6 | List currently active companies with no eligible orders in the 90 calendar days ending on AS_OF. Include never-ordered companies and check all historical versions by company ID. |

### 4.14. Stop PostgreSQL

```bash
make down
```

Compose removes the container and network while retaining the database volume.

## 5. Environment Variables

| Variable | Default or example | Description |
|---|---|---|
| `POSTGRES_DB` | `b2b` | Transactional database name |
| `POSTGRES_USER` | `b2b_user` | PostgreSQL username |
| `POSTGRES_PASSWORD` | User-defined | Local PostgreSQL password |
| `POSTGRES_HOST` | `localhost` | Host used by the Python client |
| `POSTGRES_PORT` | `5432` | Published PostgreSQL port |
| `DUCKDB_PATH` | `data/warehouse.duckdb` | Analytical database file location |

Compose publishes PostgreSQL on the local loopback interface (`127.0.0.1`).

## 6. Available Make Commands

| Command | Description |
|---|---|
| `make help` | Display available commands (also the default for `make`) |
| `make setup` | Install dependencies and initialize DuckDB |
| `make up` | Start PostgreSQL |
| `make init-source` | Create the PostgreSQL schema and tables |
| `make init-warehouse` | Initialize DuckDB schemas and tables |
| `make generate-b2b` | Populate the empty source in four stages |
| `make load-b2b` | Load B2B dimensions and facts and reconcile sales |
| `make preview-changes` | Simulate source changes and roll back |
| `make generate-changes` | Commit one source change batch after the initial warehouse load |
| `make generate-weblogs` | Generate two Apache combined log arrivals |
| `make load-weblogs` | Load or resume all log files in WEBLOG_DIR |
| `make load-marketing` | Synchronize the complete lead workbook |
| `make reports` | Preview and export analytical reports |
| `make down` | Stop PostgreSQL and remove the container |
| `make status` | Display container status |
| `make test` | Execute automated tests |

## 7. Automated Testing

Run `make setup`, `make up` and `make init-source` before testing. The pytest suite checks

- PostgreSQL authentication and the active database and user.
- Read-only access to the configured DuckDB warehouse.
- Persistence across connections using a separate temporary DuckDB file.
- Rejection of duplicate company CUITs and zero order quantities.
- Preservation of both order prices when current prices change.
- Atomic step rollback, checkpoint persistence and retry in a temporary DuckDB file.
- Weblog classification, quarantine lineage, cross-file duplicates, late events and batch recovery.
- Marketing rejection rules, corrections, snapshot replay and late company matching.

Source tests roll back their transactions. PostgreSQL identity sequences can
still advance. Use a local development database.

Run the complete suite with `make test`. To run only the connectivity tests:

```bash
uv run --locked --env-file .env pytest -v tests/test_connectivity.py
```

## 8. Data Persistence

### PostgreSQL

The Compose volume `postgres_data` preserves transactional data across
container restarts and recreation. This allows successive incremental loads
to use the same source database.

### DuckDB

DuckDB runs inside the Python process and stores the warehouse in
`data/warehouse.duckdb` by default. No separate database service is required.

### Local files

Git ignores `.env`, the `.venv/` virtual environment, files under `data/`,
Python bytecode caches and the pytest cache. Keep private inputs under `data/`.

## 9. Troubleshooting

| Problem | Suggested action |
|---|---|
| Docker daemon unavailable | Verify Docker is running and accessible from your terminal. |
| PostgreSQL port already in use | Change `POSTGRES_PORT` in `.env` and run `make up` again. |
| PostgreSQL connection refused | Run `make up` and check `make status`. |
| PostgreSQL authentication failure | Check the credentials used when the volume was initialized. Editing `.env` alone does not reset an existing database password. |
| DuckDB database missing | Check `DUCKDB_PATH` and run `make setup`. |
| DuckDB file locked | Close other processes holding incompatible database connections. |
| Missing Python dependencies | Run `make setup`. |
