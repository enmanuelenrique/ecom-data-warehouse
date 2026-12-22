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

### 4.5. Run automated tests

```bash
make test
```

### 4.6. Stop PostgreSQL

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
| `make down` | Stop PostgreSQL and remove the container |
| `make status` | Display container status |
| `make test` | Execute automated tests |

## 7. Automated Testing

Run `make setup` and `make up` before testing. The pytest suite checks:

- PostgreSQL authentication and the active database and user.
- Read-only access to the configured DuckDB warehouse.
- Persistence across connections using a separate temporary DuckDB file.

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
