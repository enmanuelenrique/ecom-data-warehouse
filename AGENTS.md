# Toptal DE screening — instructions for Codex

## Read before working
Read these four documents in order:
1. [Official requirements](docs/requirements.md) — source of truth for the assessment.
2. [Proposed architecture](docs/architecture.md) — design guidance, not yet screener-approved.
3. [Implementation plan](docs/implementation_plan.md) — suggested milestones and acceptance criteria.
4. [Progress and decisions](docs/progress.md) — update as work proceeds.

The user is a senior data engineer with SQL/Redshift, ETL, dbt and Airflow experience. This screening explicitly permits AI assistance. Explain decisions clearly so the candidate can defend them.

## Hard constraints
- Screener approval is NOT confirmed. Until the user confirms alignment, only inspect the environment and repository, help with planning and resolve setup questions. Do not start significant implementation.
- Submission deadline: seven calendar days from receiving the requirements, and all code/materials must be committed at least six hours before the final interview. Use the earlier applicable cutoff. Confirm dates with user.
- Keep the screener informed of significant decisions, blockers, changes and scope trade-offs. Do not contact them or push/submit without user authorization.
- No credentials, tokens, private source data or sensitive payloads in commits, logs or generated examples. Use local environment variables, ignored .env and synthetic data; provide .env.example with placeholders. Confirm whether provided spreadsheet may be committed; otherwise keep it local and document how to obtain it. Never request that credentials be pasted into chat.
- Preserve existing files; inspect git status before editing. Never overwrite unrelated changes or use destructive git commands. Review diffs and tests before reporting completion.

## Proposed stack (pending screener alignment)
Python 3.12, uv with committed lockfile, PostgreSQL transactional source in Docker Compose, persistent DuckDB analytical target, SQL-first transformations, psycopg, Faker, openpyxl/pandas as needed, pytest, Make, Markdown/Mermaid. Prefer direct Python CLI over Airflow/dbt/Spark or cloud services. Do not add frameworks without clear benefit and user agreement.

## Engineering principles
- Scope to the assessment; build an end-to-end vertical slice first. Use clear modules; avoid custom framework overengineering.
- Keep source/staging/warehouse and audit/quarantine responsibilities distinct. Prefer set-based SQL and bulk ingestion, bounded batches, deterministic synthetic data.
- Support initial and incremental loading; stable keys, transactional stage/batch commits, replay-safe merges, checkpoints advanced atomically with target changes. Preserve historical dimension state with SCD2.
- Preserve invalid records with reason, input provenance, and run metadata. Reconcile all row outcomes including duplicates/no-ops and corrected rows; reconcile sales amounts.
- Store SQL as reviewable files where useful. Use UTC timestamps and explicit DECIMAL monetary types, explicit grain/keys and documented business assumptions.
- Write meaningful tests for violations as well as happy paths; test changes, cancellations, replay and restart. Run tests and report actual results, not claimed results.
- Maintain documentation and progress after each milestone, record decisions, limitations, commands run, tests and actual remaining work. Avoid claiming approval or completion that has not been confirmed.

## First task
Inspect only: confirm WSL, current directory/repository, git status, Docker/Compose connectivity, uv/Python 3.12 and Make availability, existing files and missing dependencies. Do not modify files, install anything, push, or write application code until disposition is agreed. Ask the candidate to confirm screener approval and whether the marketing spreadsheet is available before implementation.
