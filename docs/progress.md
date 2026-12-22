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
- [ ] Screener response and approval — explicitly NOT confirmed.
- [ ] Exact assignment receipt, deadline and final interview date/time.
- [ ] TopTracker installed/started and actual remaining hours.
- [ ] Marketing workbook received? Actual columns, sheets and quality issues unknown.
- [ ] Codex authentication confirmed?
- [ ] GitLab repo cloned/open in WSL? Git access and current working tree verified?
- [ ] Docker Desktop WSL integration, Docker/Compose runtime, uv/Python 3.12, Make and Git versions verified?
- [ ] Confirm country correlation, revenue definition, conversion logic and active/status assumptions once data is inspected.

## Progress log template (append after each milestone)
| Date | Milestone / change | Tests or verification | Actual tracked time / remaining | Decisions, issues and next action |
|---|---|---|---|---|
| 2026-12-21 | ChatGPT project planning and local Codex handoff | No implementation tests | Unknown; candidate to record | Email sent; waiting on alignment, setup inspection and workbook |

Update this document as facts change. Communicate significant changes or blockers to screener through the candidate. Keep proposals separate from confirmed decisions; never mark an item done without evidence. Do not store credentials here.
