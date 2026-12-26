# Display available commands when running 'make' without arguments.
.DEFAULT_GOAL := help

# These targets represent actions rather than files to build.
# Always execute them, even if a file or directory with the same name exists.
.PHONY: help setup up init-source init-warehouse down status test
.PHONY: generate-b2b preview-changes generate-changes load-b2b
.PHONY: generate-weblogs load-weblogs load-marketing reports

PYTHON := uv run --locked --env-file .env python
WEBLOG_DIR ?= data/weblogs
RECORDS ?= 500000
SEED ?= 42
BATCH_SIZE ?= 25000

# List available commands.
# The '@' prefix suppresses command echoing for cleaner output.
help:
	@echo "Available commands:"
	@echo "  make setup   - Install dependencies and initialize DuckDB"
	@echo "  make up      - Start PostgreSQL"
	@echo "  make init-source - Initialize the PostgreSQL source schema"
	@echo "  make init-warehouse - Initialize DuckDB schemas and tables"
	@echo "  make generate-b2b - Populate an empty B2B source"
	@echo "  make load-b2b - Load B2B dimensions and facts and reconcile sales"
	@echo "  make preview-changes - Simulate the change batch and roll back"
	@echo "  make generate-changes - Commit changes after the initial warehouse load"
	@echo "  make generate-weblogs - Generate two immutable Apache log arrivals"
	@echo "  make load-weblogs - Resume ingestion from committed file checkpoints"
	@echo "  make load-marketing - Synchronize the complete lead workbook"
	@echo "  make reports - Export all reports or select REPORT=1..6 and AS_OF=YYYY-MM-DD"
	@echo "  make down    - Stop PostgreSQL"
	@echo "  make status  - Display container status"
	@echo "  make test    - Run automated tests"

# Prepare the local development environment.
# Requires a configured .env file.
setup:
# Install the exact dependency versions recorded in uv.lock.
	uv sync --locked
# Create the local data directory if it does not already exist.
	mkdir -p data
# Initialize the persistent DuckDB database without overwriting existing data.
	uv run --locked --env-file .env python -c "import os, duckdb; duckdb.connect(os.environ['DUCKDB_PATH']).close()"

# Start PostgreSQL in the background and wait until it is healthy.
up:
	docker compose up -d --wait

# Read all scripts before sending any SQL. A read failure stops initialization.
# Expand connection variables inside the container and roll back on SQL errors.
init-source:
	sql=$$(cat sql/source/*.sql) && printf '%s\n' "$$sql" | \
	    docker compose exec -T postgres sh -c \
	    'psql -X -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -v ON_ERROR_STOP=1 --single-transaction -f -'

# Apply warehouse DDL atomically without loading source data.
init-warehouse:
	$(PYTHON) -m toptal_de.database

# Each stage commits separately. Keep dependent stages in order even with make -j.
generate-b2b:
	$(PYTHON) generators/b2b.py --stage companies
	$(PYTHON) generators/b2b.py --stage customers
	$(PYTHON) generators/b2b.py --stage products
	$(PYTHON) generators/b2b.py --stage orders

# FAIL_AFTER=companies deliberately stops the run after the company commit.
load-b2b:
	$(PYTHON) -m toptal_de.b2b $${FAIL_AFTER:+--fail-after "$$FAIL_AFTER"}

preview-changes:
	$(PYTHON) generators/b2b_changes.py

# Preserve the baseline until the warehouse has captured it.
generate-changes:
	$(PYTHON) generators/b2b_changes.py --apply

# Use a fresh directory for a new dataset. Existing arrivals are immutable.
generate-weblogs:
	$(PYTHON) generators/weblogs.py --records "$(RECORDS)" --seed "$(SEED)" --output "$(WEBLOG_DIR)"

load-weblogs:
	$(PYTHON) -m toptal_de.weblogs --batch-size "$(BATCH_SIZE)" "$(WEBLOG_DIR)"/*.log

# The workbook is a complete snapshot. Load company history first.
load-marketing:
	$(PYTHON) -m toptal_de.marketing

reports:
	$(PYTHON) -m toptal_de.reports $${REPORT:+--report "$$REPORT"} $${AS_OF:+--as-of "$$AS_OF"}

# Remove containers and networks while preserving database volumes.
down:
	docker compose down

# Display container status, health and exposed ports.
status:
	docker compose ps

# Run all automatically discovered tests using the project environment.
# Run setup, up and init-source before the first test run.
test:
	uv run --locked --env-file .env pytest -v
