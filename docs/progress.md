# Project progress and decision log

Handoff prepared 2026-12-21 (Madrid local date). This records what the user confirmed in the ChatGPT conversation; it is not a live inspection of the user's machine or GitLab.

## Confirmed facts
- Task: DE|ETL|Toptal-Logs 2026, B2B e-commerce data engineering take-home assessment.
- Official assignment provided and sanitized in requirements.md. AI-assisted development is explicitly allowed; alignment with screener is mandatory before significant implementation.
- The user sent an email proposing Python/PostgreSQL/DuckDB/Docker Compose/SQL/Pytest, incremental/idempotent ingestion, SCD2, batch log processing, DQ/quarantine, audit, reconciliation and tests.
- User reports using VS Code connected to WSL, with the Codex extension installed.
- User has ChatGPT Plus and intends to work locally using Codex in VS Code.
- No application code is included in this archive; no implementation or test results have been verified in this conversation.

## Proposed, not approved by screener
| Decision | Status |
|---|---|
| PostgreSQL OLTP simulation + DuckDB persistent analytical warehouse | Proposed by candidate to screener; response unconfirmed |
| Python CLI and SQL-first ETL, single writer process | Proposed |
| uv/Python 3.12, Docker Compose, Make, Pytest | Proposed; verify local availability |
| Raw/staging/warehouse/audit/quarantine separation | Proposed |
| SCD2 company dimension, star schema, item-level fact | Proposed |
| Per-entity watermarks, file arrival checkpoints, transactional restart | Proposed |
| Exact full-line hash dedup and synthetic IP-to-country mapping | Proposed; verify with generator and document limitations |
| Business report definitions and marketing conversion matching | Draft assumptions; profile input and clarify as needed |
| 15-hour allocation | Planning estimate; actual tracked time unknown |

## Environment plan
Windows: VS Code UI, WSL2/Ubuntu, Docker Desktop with WSL integration, optionally DBeaver, TopTracker.
WSL: repository in Linux filesystem (e.g. ~/projects/toptal-de, not /mnt/c), Git, uv-managed Python 3.12 and environment, Make, Codex IDE extension, Python/Pylance/Ruff as needed. PostgreSQL via container, DuckDB via Python package. Node/npm and Codex CLI are optional; the IDE extension alone is sufficient.

Proposed read-only checks in VS Code WSL terminal:
```bash
pwd
lsb_release -ds
git --version
git status --short --branch
docker --version
docker compose version
docker info
uv --version
uv python list --only-installed
make --version | head -n 1
```
After user consent, Docker hello-world can validate runtime by pulling/running an image; it is not strictly read-only (may change local image cache). If repo not yet cloned, use the private URL supplied by Toptal and authenticate locally. Do not disclose repository credentials; rotate the originally shared password if possible or request replacement via Toptal.

When the environment is verified and screener approval confirmed, use the implementation plan. First ask Codex to read the docs, summarize understanding, inspect repository/environment, and propose the next smallest task. No application changes until permitted.

## Open items / blockers
- [x] Candidate confirmed screener approval of the proposed architecture.
- [ ] Exact assignment receipt, deadline and final interview date/time.
- [ ] TopTracker installed/started and actual remaining hours.
- [x] Marketing workbook received and [profiled](marketing_data_profile.md). Keep it local pending permission to commit.
- [ ] Codex authentication confirmed?
- [ ] GitLab repo cloned/open in WSL? Git access and current working tree verified?
- [ ] Docker Desktop WSL integration, Docker/Compose runtime, uv/Python 3.12, Make and Git versions verified?
- [ ] Confirm country correlation, revenue definition, conversion logic and active/status assumptions once data is inspected.

## Progress log template (append after each milestone)
| Date | Milestone / change | Tests or verification | Actual tracked time / remaining | Decisions, issues and next action |
|---|---|---|---|---|
| 2026-12-21 | ChatGPT project planning and local Codex handoff | No implementation tests | Unknown; candidate to record | Email sent; waiting on alignment, setup inspection and workbook |
| 2026-12-22 | Architecture approval confirmed. Step 4 initialized the Python package with uv 0.14.0. | `uv --no-cache init --python 3.12 --no-python-downloads` and `uv --no-cache python pin 3.12 --no-python-downloads` succeeded. Verified Python 3.12, parsed TOML and ran main() directly from src. | Unknown | Next configure .gitignore. Workbook availability remains open. |
| 2026-12-22 | Step 5 left .gitignore empty. Add rules as paths are introduced. | Verified .aws is an empty mount point and checked Git status. | Unknown | Add .venv/ when installing dependencies and protect secrets and private inputs before creating them. |
| 2026-12-22 | Step 6 added .venv/ to .gitignore and generated uv.lock with `uv add duckdb "psycopg[binary]" faker openpyxl` and `uv add --dev pytest`. | `uv tree --locked` and `uv run --locked` verified Python 3.12.16, runtime imports and pytest 9.2.0. Git ignores .venv/. No application tests yet. | Unknown | Next configure PostgreSQL in Docker Compose. |
| 2026-12-22 | Steps 7–8 configured PostgreSQL and DuckDB. Candidate confirmed psql and psycopg connectivity and initialized the warehouse. | `docker compose config --quiet` and `docker compose up -d --wait` succeeded. | Unknown | Connectivity tests require a running PostgreSQL service, .env and an existing DuckDB file. |
| 2026-12-22 | Step 9 added tests/test_connectivity.py. | `uv run --locked --env-file .env pytest -q tests/test_connectivity.py` passed all 3 checks with local network access after the sandbox blocked PostgreSQL. Warehouse opened read-only. Persistence tested on a temporary file. | Unknown | Next automate setup and document commands. |
| 2026-12-22 | Steps 10.1–10.3 added the Makefile and README. | Ran `make help`, `make setup`, `make up`, `make status` and `make test`. All 3 tests passed before and after `make down` and `make up`. DuckDB checksum unchanged. | Unknown | Step 10.4 will verify setup from a clean environment before the infrastructure commit. |
| 2026-12-22 | Step 10.4 verified a clean working copy with a separate Compose project on port 5433. | Ran make setup, up, status and test. All 3 tests passed on fresh setup, repeated setup and after container recreation. Lockfile unchanged. Removed temporary resources with docker compose down -v and deleted the temporary directory. Original service healthy on 5432. | Unknown | Same host and caches. Review and commit infrastructure documentation and Makefile. |
| 2026-12-22 | Step 11.0.2 [marketing profile](marketing_data_profile.md). Agreed on company conversion via synthetic CUIT, controlled generator overlap, conflicting ID quarantine and a global customer bridge. Capture supplier and selling prices per order line. | Read-only openpyxl checks confirmed 3,500 rows and 28 conflicting lead IDs. | Unknown | Clarify checksum expectations and conversion denominator before ETL. Next review source DDL. |

Update this document as facts change. Communicate significant changes or blockers to screener through the candidate. Keep proposals separate from confirmed decisions; never mark an item done without evidence. Do not store credentials here.
