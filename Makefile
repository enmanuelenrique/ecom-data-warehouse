# Display available commands when running 'make' without arguments.
.DEFAULT_GOAL := help

# These targets represent actions rather than files to build.
# Always execute them, even if a file or directory with the same name exists.
.PHONY: help setup up down status test

# List available commands.
# The '@' prefix suppresses command echoing for cleaner output.
help:
	@echo "Available commands:"
	@echo "  make setup   - Install dependencies and initialize DuckDB"
	@echo "  make up      - Start PostgreSQL"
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

# Remove containers and networks while preserving database volumes.
down:
	docker compose down

# Display container status, health and exposed ports.
status:
	docker compose ps

# Run all automatically discovered tests using the project environment.
# Connectivity tests require PostgreSQL to be running and DuckDB initialized.
test:
	uv run --locked --env-file .env pytest -v
