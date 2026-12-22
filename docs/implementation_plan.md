# Implementation plan — proposed, pending approval

The user has sent the technology proposal to the screener. Do not start significant implementation until alignment is confirmed. These are planning estimates, not actual tracked hours; revise using the remaining TopTracker balance. The entire assessment, including engineering-related preparation and planning, must stay inside the 15-hour client budget unless extra time is explicitly approved. Recording the final video is specifically excluded. Deadline is seven calendar days after receipt, and at least six hours before the final interview; confirm actual dates.

## Phases and acceptance criteria

| Phase | Hours | Acceptance criteria |
|---|---:|---|
| 1. Preparation/alignment | 0.5 | Verify access, terms, environment, approval, spreadsheet availability and remaining budget. |
| 2. Infrastructure | 1.0 | Reproducible Compose Postgres, uv project + lockfile, ignored data/secrets, DuckDB init, documented commands. |
| 3. B2B generator | 1.5 | Relational schema, configurable deterministic data, explicit inserts/updates/cancellations across subsequent batches. |
| 4. Warehouse model | 1.5 | DDL for dimensions, facts, raw/staging, audit and quarantine with grains and keys; SCD2 contract. |
| 5. Core ETL framework | 2.0 | CLI, transactions, stable batch/checkpoints, failure handling and audit. Demonstrate company vertical slice early. |
| 6. B2B ETL | 2.0 | Initial and incremental load, SCD2, sales facts, cancellations and basic business reconciliation. |
| 7. Weblog ETL | 2.0 | Configurable generator including ~500k records and required anomalies; bounded processing, stable dedup, geography/device and late arrival. |
| 8. Marketing ETL | 1.5 | Profile supplied spreadsheet, documented normalization and validation, quarantine and correction metrics, conversion linkage. |
| 9. Reports/testing | 1.5 | All six SQL reports; regression tests for transformation, data quality, idempotency, incremental changes and recovery. |
| 10. Docs/submission | 1.5 | Architecture/data model/assumptions, all deliverables, verification of clean run, TopTracker reports and timely commit. |
| **Total** | **15.0** | Reprioritize based on actual measured effort. |

Work can overlap/reorder: incrementally implement schema, audit, generator and ETL for companies first to prove the design before expanding to all source entities. Do not wait until the end to test. Prefer a simple correct solution over generic abstractions.

## Immediate pre-implementation steps

1. User confirms screener response and records exact received/due/interview dates.
2. User confirms marketing spreadsheet availability and profiles it when available; ask screener for it if missing.
3. Inspect local WSL tools, git remote/status and existing files. Authenticate locally without disclosing credentials. Verify Docker Desktop's WSL integration.
4. Confirm remaining TopTracker budget and document any changes to the draft stack or assumptions.
5. After approval, begin the company end-to-end vertical slice. Keep a working solution at each milestone.

## Work sequence after approval

- **Vertical slice:** PostgreSQL companies -> incremental extraction -> raw/staging -> dim_company SCD2 -> atomic audit/watermark. Test run, repeat, change company name, assert original + current dimension versions and history.
- **Transactional reporting:** add customers/suppliers/products/catalog/orders/items, realistic generator and changes. Preserve historical prices and update cancellation status across facts. Run reconciliation.
- **Web:** generate normal and faulted batches including late arrivals, validate parser, process in chunks, classify users/devices and geography. Verify file replay and across-file duplicates, metrics and correlation.
- **Marketing:** inspect actual schema before deciding matching rules; implement safe normalization, duplicate handling, quarantine and conversion. Demonstrate replays and references.
- **End-to-end reports/tests:** capture outputs of six SQL reports against dataset; use fixed as-of date in tests. Simulate failure after a successfully committed stage; verify resumed execution does not alter previous committed results or duplicate data.
- **Polish:** clean environment setup, README, test command/output, limitations, architecture diagram and data model, TopTracker report. Confirm private data ignored and review final git diff/status.
- **Video/interview:** record concise explanation and demo after project completion; recording time excluded from budget. Prepare to explain design, allocation, trade-offs, shortcomings, incremental/repeated execution, restart and scale evolution.

## Verification checklist

- [ ] Initial load on a fresh PostgreSQL/DuckDB environment.
- [ ] Second run unchanged produces no new facts or spurious SCD2 versions.
- [ ] Source inserts and updates processed without full reload; cancellation and dependent header changes handled.
- [ ] Late weblog arrives in a subsequent input batch and is retained; duplicates do not inflate counts.
- [ ] Malformed/invalid rows retained with reason and provenance; corrected rows are traceable.
- [ ] Pending references have documented remediation; invalid references are not silently dropped.
- [ ] Forced failure after a committed stage; retry resumes/checkpoints correctly, no data duplication/corruption; metrics verify outcomes.
- [ ] Audit includes run/step, start/finish/status, records read/written/rejected and marker/error; reconciliation accounts for duplicate and unchanged rows, and sales.
- [ ] All six reports execute with sensible nonempty results where fixture supports them and assumptions are documented.
- [ ] Automated tests: at minimum transformation/business rule, DQ and idempotency/incremental/restartability; recommended explicit recovery and SCD2 tests.
- [ ] ~500,000 logs processed on normal hardware; actual runtime/scale trade-offs documented.
- [ ] Reproduce documented commands on a clean environment with pinned dependencies.

## Final submission checklist (from official requirements)
- [ ] Source code and environment/infrastructure configuration.
- [ ] Both source data generators; generated datasets need not be committed unless instructed; document how to generate.
- [ ] Schema/migrations and ETL.
- [ ] Automated tests.
- [ ] Six report queries/equivalent.
- [ ] Architecture diagram.
- [ ] TopTracker report(s).
- [ ] README: architecture, rationale, model, assumptions, incremental/idempotency/restart, DQ, reconciliation, scalability, trade-offs, known limitations, incomplete items and future steps.
- [ ] Commit all materials to assigned private GitLab repository by applicable cutoff; user authorizes push/submission.
- [ ] Record concise video showing architecture, commands, pipeline, DQ/restart, reports, decisions and limits.
- [ ] Attend final interview on time.

## Budget management
At each milestone ask for actual TopTracker time consumed and remaining. Protect time for reports, tests and README; avoid infrastructure extras. If a scope/budget risk emerges, summarize what's left, priority, estimate and trade-off; candidate requests approval before exceeding the cap. Stop at 15 hours absent explicit additional approval. Clearly document omitted requirements, reasons and next steps. Never fabricate time or tests.
