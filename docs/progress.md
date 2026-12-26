# Project progress and decision log

The candidate confirmed screener approval before implementation. The initial
handoff below reflects 2026-12-21. See the dated progress log for subsequent
decisions and the [architecture](architecture.md) for the implemented design.

## Confirmed facts
- Task: DE|ETL|Toptal-Logs 2026, B2B e-commerce data engineering take-home assessment.
- Official assignment provided and sanitized in requirements.md. AI-assisted development is explicitly allowed; alignment with screener is mandatory before significant implementation.
- The user sent an email proposing Python/PostgreSQL/DuckDB/Docker Compose/SQL/Pytest, incremental/idempotent ingestion, SCD2, batch log processing, DQ/quarantine, audit, reconciliation and tests.
- User reports using VS Code connected to WSL, with the Codex extension installed.
- User has ChatGPT Plus and intends to work locally using Codex in VS Code.
- No application code is included in this archive; no implementation or test results have been verified in this conversation.

## Original proposals at handoff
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

## Open items at handoff
- [x] Candidate confirmed screener approval of the proposed architecture.
- [ ] Exact assignment receipt, deadline and final interview date/time.
- [ ] TopTracker installed/started and actual remaining hours.
- [x] Marketing workbook received and [profiled](marketing_data_profile.md). Keep it local pending permission to commit.
- [ ] Codex authentication confirmed?
- [ ] GitLab repo cloned/open in WSL? Git access and current working tree verified?
- [ ] Docker Desktop WSL integration, Docker/Compose runtime, uv/Python 3.12, Make and Git versions verified?
- [ ] Confirm country correlation, revenue definition, conversion logic and active/status assumptions once data is inspected.

## Progress log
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
| 2026-12-22 | Step 11.1 created the b2b PostgreSQL schema. | Ran `docker compose exec -T postgres psql -U b2b_user -d b2b -v ON_ERROR_STOP=1 -f - < sql/source/001_create_schema.sql` twice. Verified unchanged schema OID, owner b2b_user and comment in pg_namespace. | Unknown | Next review companies and suppliers DDL. |
| 2026-12-22 | Batch A scripts 002–005 define ten source tables. Deferred triggers and secondary indexes by agreement. | Static review of keys and references only. PostgreSQL execution pending Batch C. | Unknown | Generator updates must explicitly advance updated_at. Test this during incremental load validation. |
| 2026-12-22 | Steps 11.8.1–11.8.3 initialized the empty b2b schema. | Applied SQL files 001–005 twice with `psql -v ON_ERROR_STOP=1 --single-transaction -f -`. Compared pg_class and pg_constraint snapshots. All 10 table IDs and 42 constraint IDs and definitions were unchanged (10 primary, 11 foreign, 5 unique, 16 check). | Unknown | Next review constraint behavior tests. No data inserted. |
| 2026-12-22 | Step 11.8.4 tested duplicate CUIT, zero quantity and preservation of both order prices. | `uv run --locked --env-file .env pytest -v tests/test_source_schema.py` passed 3 tests. `make test` passed 6. All ten tables remained empty after each run. | Unknown | Step 11.9 must document and automate source initialization before testing a fresh checkout. |
| 2026-12-22 | Step 11.9 added make init-source, README instructions and [source model](source_model.md). | `make help`, two `make init-source` runs preserved existing table IDs, `make test` passed 6 tests in 0.38s. | Unknown | Next implement deterministic B2B generation with explicit updated_at handling. |
| 2026-12-22 | Steps 12.1–12.2 ran `uv run --env-file .env python generators/b2b.py --seed 42 --companies 2000 --suppliers 100`. Requires the local workbook. | Reproduced business attributes, verified 2,000 unique CUITs, 1,907 active companies across eight countries, 100 supplier roles (99 eligible), 1,114 matching keys and 58 reserved. Repeat load refused. All six tests passed. | Unknown | Next add customers and platform users. Reuse existing companies. IDs and timestamps are database-generated. |
| 2026-12-22 | Step 12.3 ran `uv run --env-file .env python generators/b2b.py --stage customers --seed 42 --customers 20000 --relationships 25000 --users 5000`. | Verified unique documents and usernames, ages 18–85 as of 2026-12-22, 15,000 single and 5,000 dual associations, active company links, 4,734 active users, unchanged companies and suppliers, repeat load refused. `make test` passed 6. | Unknown | Next generate products and pricing. |
| 2026-12-22 | Step 12.4 ran `uv run --env-file .env python generators/b2b.py --stage products`. | Verified 1,000 SKUs across 8 categories, 3 offers each from 99 eligible suppliers overall, 50,000 listings across 1,907 active buyers, no self-purchases or violations of rounded 10–35% markup. Repeat refused. `make test` passed 6. | Unknown | Next generate orders and capture both unit prices. |
| 2026-12-22 | Step 12.5 ran `uv run --env-file .env python generators/b2b.py --stage orders` (seed 42, 18 UTC calendar months through Dec 22, 2026 inclusive, buyer country as destination). | 50,000 headers, 150,295 lines (1–5 each), 8 countries, 5 statuses, zero price mismatches or inactive customer links. 134 active companies without eligible orders in 90 days. `make test` passed 6. | Unknown | Before changes, confirmed/shipped/delivered totals were 740,316 units, USD 368,130,448.62 gross and USD 300,538,743.58 supplier revenue. Next plan incremental scenarios. |
| 2026-12-22 | Step 12.6 added generators/b2b_changes.py for one demo batch using the original workbook and seed 42. | `uv run --env-file .env python generators/b2b_changes.py` previewed 58 companies, 100 orders, 306 lines, 20 cancellations, 20 renames, 50 customer updates, 5 deactivations and 538 price changes. Verified replay skipped, old lines preserved, totals restored and 6 tests passed. | Unknown | Reserved IDs guard replay. Rollback advances sequences. Defer --apply until after initial warehouse load. Next integrate generator commands. |
| 2026-12-22 | Step 12.7 integrated B2B generator targets and README recovery steps. | `make help`, `make -n generate-b2b generate-changes`, `make preview-changes` (rolled back), `make test` (6 passed). | Unknown | Write targets dry-run only. Preserve baseline until initial warehouse load. |
| 2026-12-22 | Batch A1 created five DuckDB schemas, dimensions, facts, audit and quarantine tables. | Ran `make init-warehouse` twice, confirmed 11 empty tables and read-only PostgreSQL access. `make test` passed 7 including rollback and retry after reopening DuckDB. | Unknown | Next load companies and validate SCD2. Hard interruption handling remains pending. |
| 2026-12-22 | Batch A2 implemented incremental company history. | Two `make load-b2b` runs inserted 2,000 then zero. All current attributes matched PostgreSQL. `make test` passed 9 including isolated SCD2, quarantine and rollback checks. | Unknown | Five-minute overlap. A3 must handle orders predating the first observed company version. Keep source changes pending. |
| 2026-12-22 | A3 added Type 1 dimensions, order and sales facts. Earliest company version covers older orders. | Two `make load-b2b` runs reconciled 134,792 eligible lines, 740,316 units, USD 368,130,448.62 gross and USD 300,538,743.58 supplier revenue. Replay wrote zero business rows. `make test` passed 10. | Unknown | A4 incremental changes and recovery pending. No source changes applied. |
| 2026-12-22 | A4 committed the one-time synthetic change batch with `make generate-changes`. | `make load-b2b FAIL_AFTER=companies` failed as intended. Only companies advanced. Two normal loads recovered and replayed with identical fingerprints and zero replay writes. Verified 20 expired versions, 2,058 current companies, 50,100 orders, 150,601 lines and unchanged old prices. | Unknown | Reconciled 135,035 eligible lines, 741,630 units, USD 368,727,599.27 gross and USD 301,024,383.60 supplier revenue. `make test` passed 11. Next weblogs. |
| 2026-12-23 | B1 ran `uv run --locked --env-file .env python generators/weblogs.py --records 500000 --seed 42` after restoring Docker Desktop connectivity and running `make up`. | Counted two 250,000-line arrivals. Independent scan verified 10,000 duplicates (5,000 across files), 5,000 malformed, 2,500 invalid dates, 25,000 anonymous, 10,000 unknown agents, 15,000 unique late events. All 4,734 users had multiple IPs across the dataset. | Unknown | Output under ignored data/weblogs. Next B2–B4 ingestion. |
| 2026-12-23 | B2–B4 added weblog DDL, combined-log parsing and incremental ingestion. | Ran `make init-warehouse`, then `uv run --locked --env-file .env python -m toptal_de.weblogs` with each arrival separately and both by default. After correcting the preflight EXISTS query, 20 batches loaded 482,500 unique facts (457,500 authenticated, 25,000 anonymous), 10,000 duplicates and 7,500 rejects (5,000 malformed, 2,500 invalid times). Verified 15,000 late events, eight countries, zero replay writes and isolated rollback/retry. | Unknown | First and second arrivals took 3.886s and 4.670s locally. Input files are immutable UTF-8. Full-line hashing can collapse identical legitimate requests. Retrying unknown users requires controlled remediation. Next B5–B6 permanent tests and command documentation. |
| 2026-12-23 | B5–B6 added four isolated tests, Make targets and README instructions. | `make generate-weblogs` reproduced both files byte for byte in 2.862s. `make load-weblogs` loaded 482,500 facts in 7.800s and replayed in 0.321s without new facts or rejects. `make test` passed 15 tests. | Unknown | Benchmark used a temporary directory and warehouse with company history. Next marketing ingestion. |
| 2026-12-23 | C1–C3 implemented [marketing snapshots](marketing_data_profile.md) with three rejection rules. | Ran `uv run --locked --env-file .env python -m toptal_de.marketing` twice. 3,358 accepted, 142 rejected, 121 corrected, replay skipped. Temporary fixture verified exact duplicates, pending reference resolution and deletion. | Unknown | C4 permanent tests and Make integration pending. |
| 2026-12-23 | C4 added three synthetic marketing tests, README instructions and make load-marketing. | `make load-marketing` skipped the unchanged snapshot. `make test` passed 18 tests in 1.62s. | Unknown | Next implement six SQL reports. |
| 2026-12-26 | D1–D3 implemented six SQL reports and local CSV exports. | Ran `make reports REPORT=3 AS_OF=2026-12-22` and `make reports`. Verified totals and rankings. Dec 26 UTC cutoff yielded USD 243,441,909.78 rolling sales and 195 inactive buyers. PostgreSQL was stopped. After `make up`, `make test` passed 19. | Unknown | Final verification, documentation, tracker reports and submission pending. |

| 2026-12-26 | E reviewed deliverables and added the diagram, scaling notes, first run and demo guide. | Tested git archive of 813ee1c in isolated Compose with the local workbook. Ran setup, up, both initializers, B2B generation, load, marketing, change generation, simulated failure after companies, recovery, replay, marketing refresh, log generation, load, replay and reports. Final make test passed 19. Six exports contained 5, 10, 12, 1,782, 9 and 195 rows respectively. Lockfile unchanged. Temporary resources removed. | Manual TopTracker | Candidate to record video, provide tracker reports and submit before the applicable cutoff. |
