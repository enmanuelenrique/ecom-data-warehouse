# Implemented architecture

Make invokes Python commands sequentially. PostgreSQL models the operational
source. DuckDB keeps analytical tables and recovery state in one local file,
so a batch can commit its results and checkpoint together.

```mermaid
flowchart LR
    G[B2B generator] --> P[(PostgreSQL)]
    P --> B[Incremental extraction]
    L[Generated Apache logs] --> W[Batch parser]
    X[Private workbook] --> M[Snapshot reader]
    subgraph DuckDB
        R[Raw and staging] --> V[Validation and SQL transforms]
        V --> D[Dimensions and facts]
        V --> Q[Quarantine]
        V --> A[Audit and checkpoints]
    end
    B --> R
    W --> R
    M --> R
    D --> S[Six SQL reports] --> C[Local CSV files]
```

## Data model and recovery

Load B2B first. Both other loaders depend on its company history and country
codes. See [warehouse DDL](../sql/warehouse/) for keys and types.

| Input | Warehouse grain and business rules | Replay boundary |
|---|---|---|
| PostgreSQL | One company version per validity interval. Customer, product and supplier dimensions retain current values. One order header per order and one sales row per line with both captured prices. | Each entity uses an update timestamp and five-minute overlap. Merges absorb previously committed rows. |
| Weblogs | One web activity row per distinct request line. Anonymous activity is retained. | Immutable file and committed batch position. A full-line hash detects repeats across files but can collapse identical genuine requests. |
| Marketing | One accepted lead per ID, linked to campaign and, when matched, company. | A complete snapshot replaces prior membership. Workbook, reference data and reporting date determine whether to reprocess. |

Company versions include their start and exclude their end. A null end marks
the current version. Orders before the first observation use the earliest
known version. Changes between extracts cannot be reconstructed from current
source rows alone. Writers must maintain update timestamps. Backdated changes
outside the overlap require a deliberate backfill.

Confirmed, shipped and delivered orders contribute quantity times captured
selling price to gross sales and quantity times supplier price to supplier
revenue. The loader compares eligible line counts, units and both amounts
against PostgreSQL after entity commits. A mismatch needs investigation
because earlier commits persist. Report 2 selects the country with the most
authenticated requests before matching shipping country, avoiding a join
that would multiply sales by request count.

Audit tables track runs, steps and checkpoints. Quarantine preserves rejected
inputs and reasons. See the [marketing profile](marketing_data_profile.md)
for validation and corrections. Rerunning after interruption retries
uncommitted work. A hard kill can leave a stale running status. Inspect the
last committed checkpoint before retrying. Unknown log users require manual
review. The [demo](../README.md#short-demo) covers a controlled failure.

## Scaling and additional budget

The local design favors simple recovery and a single writer. Reading 5,000
source rows or 25,000 log lines at a time bounds input buffers. Full sales
reconciliation still scans growing history. Measure extraction and scan
times first, then reconcile changed orders per run with periodic full checks.

At tens to hundreds of millions of requests daily, Python parsing, hash
lookups and local disk throughput are likely bottlenecks. Partition immutable
files by arrival date and process independent files in parallel into Parquet.
Track completed files in a manifest, preserve event time for late arrivals
and deduplicate across partitions before publishing. Move merges to a shared
analytical engine when one writer cannot keep up. Benchmark replay and late
events before increasing concurrency.

With more budget, prioritize hard-stop recovery tests and automated retries
for unresolved references. Use source change capture if every intermediate
company version or physical deletion must be observed.

---

# Historical proposal

The following sections preserve the initial design for comparison. The
implementation summary above and the README describe current behavior.

## Stack and rationale

| Component | Proposal | Rationale |
|---|---|---|
| Transactional source | PostgreSQL in Docker Compose | Realistic relational B2B OLTP, FK/unique constraints and realistic updates |
| Analytical target | Persistent DuckDB file | Embedded analytical engine; columnar/vectorized queries, little infrastructure, efficient local bulk processing |
| ETL | Python 3.12 CLI, SQL files, psycopg | Thin single-process orchestration and source parsing; push relational transformations to DuckDB |
| Data generation | Python/Faker, configurable seeds and sizes | Reproducible test datasets and incremental scenarios |
| Spreadsheet | openpyxl or pandas as appropriate | Safe inspection and controlled cell/date parsing |
| Packaging/environment | uv, lockfile, Make, Docker Compose | Reproducible few-command local execution |
| Tests | pytest | Unit and integration tests using isolated databases/temp files |

DuckDB is not a transactional application server or a multi-writer replacement for PostgreSQL. Serialize warehouse writes through one process and avoid simultaneous writer tools. Validate actual installed-version SQL semantics (MERGE/upsert, constraints, transactions) with tests. No paid infrastructure, Airflow, dbt, Spark, HA or complex deployment automation needed. This is a trade-off to fit 15 hours.

## Data flow

```mermaid
flowchart LR
  PG[(PostgreSQL B2B)] --> EX[Python extraction]
  LOG[Apache log files] --> EX
  XLS[Marketing workbook] --> EX
  EX --> RAW[(DuckDB raw)]
  RAW --> STG[Staging and validation]
  STG --> WH[(DuckDB warehouse)]
  STG --> Q[(Quarantine)]
  WH --> R[Six SQL reports]
  CLI[Python CLI] -. orchestrates .-> EX
  CLI -. records .-> A[(Audit and checkpoints)]
  WH -. reconcile .-> A
```

All target logical layers can be schemas inside one persistent DuckDB database. Keep raw source provenance durable enough to support replay and quarantine; avoid gratuitous copies/full-memory loads. Staging may be temporary or persisted depending on restart boundary. Audit is separate from business-facing data. Use a single local writer so transactions are predictable.

## Source and analytical model

### PostgreSQL source proposal
- companies (company_id, unique CUIT, company_name, active flag, country, created_at, modified_at); suppliers are companies with a supplier role or subtype keyed to company.
- customers (customer_id, company relationship, unique document per defined scope, full_name, date_of_birth, timestamps).
- products (product_id, name, attributes, active flag, timestamps).
- supplier_products (supplier_id, product_id, default price, active/validity, modified_at), company_catalog (company_id, supplier_id, product_id, selling price, active, modified_at).
- orders (order_id, ordering company, end customer, order date, status, destination country if used, modified_at); order_items (item id, order id, product, supplier, quantity, captured unit price, currency if applicable, modified_at).
- Authenticated users (unique username, company_id) to map weblogs to company. Include plausible explicit mapping and country fields required by reporting. Do not identify companies by IP alone.
- Use FK constraints, deterministic IDs, decimal monetary types, timezone-aware timestamps, explicit active/status lifecycle. Generator creates realistic related data spanning at least 12 months and demonstrates changes, inserts, product inactivation, order status/cancellation and supplier/product relationship changes.
- Store actual order-item price and supplier as recorded at purchase, not the current catalog price. Support changes intentionally (e.g. active flags for logical deletes); hard deletes/true CDC are not promised.

### Warehouse proposal

| Object | Grain/key | Intent |
|---|---|---|
| dim_company | One version per company ID + effective start; surrogate key | SCD2 company name and relevant attributes; half-open validity, current flag |
| dim_customer | One per customer ID initially | Customer identity and attributes |
| dim_product | One per product ID initially | Product attributes and active status |
| dim_supplier | One per supplier ID initially | Supplier details |
| dim_country / dim_device | One per standardized category | Conformed geography and device classifications |
| dim_campaign | One per normalized campaign | Marketing grouping |
| dim_date (optional) | One per calendar day | Consistent date reporting; direct date functions also acceptable |
| fact_orders | One per order ID | Status and date, activity/no-order reporting |
| fact_sales | One per source order item (or order ID + item ID) | Quantity, captured price, gross amount, supplier, company/customer/product keys, status, order/destination geography |
| fact_web_activity | One per deduplicated event key | Event timestamp, IP/geography, authenticated username/company, device category |
| fact_marketing_lead | One per stable unique lead identity | Campaign, normalized contact, lead date, matching customer/company if known, conversion |

Use source natural keys for deterministic merge and surrogate keys for SCD2 relationships. For historical company attributes, resolve the dimension as of fact event/order timestamp where available, not blindly to the current record. Initial observed historical coverage can be limited; define a first-version fallback or unknown member, and explicitly document inferred history. No overlapping SCD2 periods, exactly one current row, no new version for unchanged attributes. Expire + insert atomically. Source snapshots cannot recover intermediate changes between polls; document that limitation. Ensure corrections to historical facts, late events and unresolved dimensions follow a consistent policy.

## Orchestrator and restart strategy

Proposed CLI: `python -m etl run` or `make run`, with logical stages for B2B dimensions and facts, weblogs, marketing, reconciliation. Small modules and reviewable SQL, not a generic orchestration framework.

1. Initialize schemas and a run ID. Record start metadata.
2. For each stage identify the input batch, watermark bounds or immutable file fingerprint. Record a running attempt.
3. Extract/stage data, validate, quarantine invalid rows, deduplicate deterministically, bulk-load and apply business changes.
4. Within the target transaction, commit business changes plus relevant quarantine, per-stage reconciliation, checkpoint and success status together. Never advance the checkpoint ahead of durable target data. Roll back on exception; persist failure/error metadata in a fresh transaction after rollback. A process kill can leave a running status; reconcile stale attempts on restart.
5. On restart use persisted checkpoints and committed batch identities, not a blind global skip or a new run ID as a dedup key. Previous committed batches stay valid; retry incomplete work. If input is mutable, preserve a deterministic batch/snapshot boundary or re-extract changes safely via overlap and upserts. New available work must not be skipped just because an earlier run succeeded.
6. Run reconciliation and mark the overall run successful only after all required stages complete. Provide a deliberate failure injection option after a successful stage and tests showing restart.

### B2B changes
Per-entity watermark using modified_at and source primary key, deterministic ordering, bounded extraction and configurable overlap to catch tied timestamps/late commits. Use upper bounds and consistent snapshots where practical; overlap mitigates, but does not guarantee all arbitrarily late commits or deletes. Source generator must maintain modified_at on changes; note CDC/transaction-order changes for production scale. Upsert by business key and guard against older updates overwriting newer ones. Handle affected dependencies: changed order headers must update affected order items/facts even if item timestamps did not change; changes to catalog/supplier relationships must not retroactively alter historical sale prices. For cancelled orders retain/upsert status and exclude in reporting rather than merely filtering on insert, which would leave previously loaded sales counted. Persist dimensions before dependent facts or use explicit pending-reference remediation. Do not rebuild whole datastore.

### Weblogs
Generate ~500,000 Apache combined records with controlled seed, configurable counts and known anomalies (duplicate lines, malformed lines, missing usernames, invalid dates, unusual agents, multiple IPs per user, late events). Example parser uses regex/full-match with robust escaping considerations and timezone-aware timestamp validation; preserve full line and source file/batch + row offset for rejected input. Stream batches (e.g. 10–50k, tune after measurement), bulk-register Arrow/dataframe or use efficient SQL rather than per-row target inserts.

Use arrival/file identity or ingestion checkpoint, not event time; new files can contain old timestamps. Immutable file digest + row offset provides replay identity but does not identify duplicate content at different offsets. For this simulated dataset, propose deduplicating exact full combined-line hashes across files as the event key. This may collapse legitimate byte-identical requests at Apache's timestamp resolution; document limitation and prefer upstream request ID in production. Do not hash just IP/user/time/agent because different requests can otherwise collapse. Retain source provenance and count duplicate rows. Anonymous valid events can be retained but excluded from authenticated reporting; unknown user mappings should be flagged/pending per policy. Unknown agent category is a valid explicit bucket, not necessarily a reject.

Simulate IP-to-country with a deterministic network mapping fixture/shared generator (no live service needed); visibly distinguish synthetic mappings from real GeoIP, recommend a licensed periodically updated IP lookup in production. Username maps to company via source users. IP can vary for the same user; use request country, not inferred company identity. Device categories proposed: desktop, mobile, tablet, bot, other/unknown, based on a documented user-agent classifier.

### Marketing
Workbook not yet provided/inspected. Profile sheets, columns, date formats, stable lead/campaign keys, actual B2B linkage before choosing rules. Ingest as a repeatable snapshot using file fingerprint/row provenance; decide source key or deterministic natural key and snapshot corrections after profiling. Normalize whitespace, casing, country synonyms and known campaign aliases; preserve original values and correction reasons. Explicit date formats/Excel dates; reject impossible/future/ambiguous dates rather than silently guessing. Validate required columns/identifiers, email syntax and entity references against the actual data. Deduplicate using documented natural keys and survivor rules; retain rejects and duplicate counts. No guessed conversion mapping.

Pending references: preserve original records and mark retryable separately from permanent invalid input; revalidate affected records when dimensions are updated (or explicitly controlled replay), merge facts without duplicates and maintain lineage/status. Document if bounded manual remediation rather than full automatic retry is chosen. Unmatched valid leads may be unconverted, not necessarily invalid; distinguish from broken mandatory references.

## Audit, DQ and reconciliation

Suggested audit tables:
- audit.run: run_id, pipeline, start/end timestamps, status, error.
- audit.step: run_id, step, attempt/batch, source, start/end, status, input fingerprint or bounds, read/written/accepted/rejected/duplicate/inserted/updated/unchanged/corrected counts, error.
- audit.checkpoint: source/entity/batch key, last durable marker, last run.
- quarantine.rejected_record: source, stable input identity, raw/relevant payload, issue code/reason, run ID and processing timestamp, retryability/status. Add correction audit with value changes or relevant payload. Protect sensitive data.

Define nonoverlapping terminal row categories, e.g. read = valid unique + duplicate + rejected/pending; valid unique = inserted + updated + unchanged (if per-row output). Corrected is a subset metric and not added again. Define how unresolved references and replays are counted. Reconcile by input batch, not total target counts versus a delta. SCD2 physical writes (expire/insert) may differ from business-row counts; track separately. Business reconciliation: accepted order item quantity and gross amount agree with matching target rows with same status and key; reconcile cancelled status/exclusions, supplier and month totals. Negative/impossible amounts, nonpositive quantities, inconsistent order/customer/company relationships, missing IDs and invalid timestamps must be explicitly tested/quarantined.

## Six required reports: proposed assumptions (confirm/document)
1. Top 5 device categories by count of authenticated, company-mapped valid distinct events; include unknown as labelled category or document exclusion.
2. Find country with highest authenticated website event count; join to sales using a conformed country code (proposed order shipping/destination country), rank top 10 products by units sold excluding cancelled orders. Use deterministic ties. Web IP country and actual sales destination are separate concepts; correlate at country level, not per-event causal attribution. If company country is used instead, explain why. Seed data for overlap and demonstrate join.
3. Monthly gross sales over rolling last 12 calendar months, including current partial month, with an explicit as-of date and zero-month handling. Sum quantity × captured price for eligible non-cancelled orders; exclude taxes/fees unless specified; clarify currency and allowed statuses.
4. Monthly revenue by supplier using eligible item-level amounts attributed to historical supplier. Explicitly label proxy as gross platform sales attributed to supplier unless supplier cost/revenue data is separately available.
5. Conversion rate per campaign = unique valid leads meeting documented conversion criterion / unique valid leads for campaign. Propose matching stable customer identifier or normalized email only if present and appropriate, optionally require conversion/first qualifying order on or after lead date. Confirm against supplied columns, document unmatched, duplicate, denominator and time-window policy; avoid one-to-many double counts.
6. Active B2B companies (explicit active flag; exclude supplier-only if defined) with no qualifying non-cancelled orders in last 90 days as of a documented date. Include never-ordered companies using anti-join; clarify status/time boundary.

Use fixed seed/as-of date in tests, define ties and empty results. Keep SQL readable and test important edge cases.

## Proposed repository layout
```
docker-compose.yml    # PostgreSQL
pyproject.toml
uv.lock
Makefile
.env.example
.gitignore
README.md
AGENTS.md
docs/
src/etl/
  cli.py
  orchestrator.py
  config.py
  sources/            # b2b, weblog, marketing
  infrastructure/     # connection, audit/checkpoints
  quality/            # validation/reconciliation
sql/                   # source and warehouse DDL, transformations, reports
generators/            # B2B and weblog scripts; changes fixture
tests/
data/                  # ignored generated/log/warehouse files; provided inputs handled safely
```
Prefer fewer modules if easier. Package and command names are suggestions, not implemented.

## Scale and trade-offs
At 500k events one process and batch SQL should suffice; benchmark actual run and report bottlenecks rather than promise throughput. At tens/hundreds of millions daily, likely bottlenecks include parsing/CPU, disk I/O, dedup/joins, single writer coordination, incremental extraction and file cardinality. Consider streamed partitioned Parquet/object storage (partition by arrival/event date as appropriate, compact small files), vectorized parsers, parallel workers with coordinated commits, distributed ingestion/warehouse or lakehouse, CDC, data catalog and automated operational observability. Retain business keys, lineage, reconciliation and idempotency contracts.
