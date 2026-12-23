# B2B E-Commerce Data Warehouse

## 1. Project Overview

This project provides the local infrastructure for a B2B e-commerce data warehouse.
The ETL pipeline will integrate three sources:

- A PostgreSQL database containing B2B business entities and transactions.
- Web server logs in Apache combined format.
- A marketing lead spreadsheet.

The pipeline will load DuckDB for business reporting, historical analysis and
data-quality monitoring. Planned capabilities include incremental processing,
replay without duplicates, failure recovery and source-to-target reconciliation.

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

### 4.11. Stop PostgreSQL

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
