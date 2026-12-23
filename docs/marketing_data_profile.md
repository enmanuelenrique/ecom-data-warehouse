# Marketing lead profile and conversion decisions

Profiled on 2026-12-22. The workbook links leads to **companies** through
`converted_company_id`. It contains no customer document number. Report 5
will measure company conversion by campaign without requiring an order.

## Source and method

Obtain the assessment workbook from the screener and keep it locally at
`data/Toptal Logs 2026 Marketing Leads.xlsx`. Its README describes synthetic
data and expects 3,500 records. Permission to commit the workbook is unconfirmed.

The read-only profile used openpyxl with `read_only=True, data_only=True`.
Iterating `Marketing_Leads` after the header yielded exactly 3,500 rows of
10 columns. All populated values were strings. Counts below precede rejection
and deduplication. Distinct counts exclude nulls and preserve raw spelling.
Whitespace counts measure rows changed by trimming the field.

| Field | Missing | Missing % | Distinct | Whitespace |
|---|---:|---:|---:|---:|
| lead_id | 9 | 0.26% | 3,463 | 0 |
| company_name | 18 | 0.51% | 310 | 10 |
| contact_name | 0 | 0% | 608 | 9 |
| email | 0 | 0% | 3,410 | 11 |
| country | 0 | 0% | 33 | 17 |
| campaign | 0 | 0% | 39 | 14 |
| created_at | 0 | 0% | 3,489 | 0 |
| converted_company_id | 2,307 | 65.91% | 1,177 | 0 |
| converted_at | 2,332 | 66.63% | 1,060 | 0 |
| source | 0 | 0% | 18 | 9 |

## Lead identity and quality

All 3,500 complete rows were distinct. The lead ID breakdown reconciles to
**3,435 singleton rows + 56 conflicting rows + 9 missing IDs = 3,500**.
The 3,435 singletons still require validation.

Each of the 28 repeated IDs occurred twice. All pairs differed in company,
contact, email and creation time. Campaign and source each differed in 23
pairs, country in 17, and each conversion field in 15. Creation time cannot
establish which record supersedes the other. Quarantine both rows in each
conflict and all missing IDs. Count any future exact replays separately.

There were 67 repeated raw email groups. Trimming and lowercasing yielded
3,410 distinct addresses. Preserve separate leads sharing an email. After
trimming, 39 rows failed a basic syntax screen requiring a single @, a
nonempty local part, a dotted domain with nonempty labels and no whitespace.
This check says nothing about deliverability.

## Normalization candidates

Trim and uppercase country values before applying explicit aliases. Use the
same country codes for orders and simulated web geography.

| Code | Additional accepted aliases | Rows |
|---|---|---:|
| AR | ARG, Argentina | 1,324 |
| BR | BRA, Brazil, Brasil | 764 |
| US | U.S., United States | 285 |
| CL | CHL, Chile | 259 |
| UY | URY, Uruguay | 243 |
| MX | — | 223 |
| CO | — | 204 |
| PY | — | 181 |
| Unresolved | Invalid, ambiguous or missing-value markers | 17 |

Of the 33 raw country values, the mapping resolves 3,483 **rows**. Preserve
the remaining 17 for investigation without inferring a country.

Trimming, case folding, replacing hyphens with spaces and treating '&' as
'and' grouped 39 campaign spellings into nine labels. Use an explicit alias
list for ingestion to avoid silently merging unfamiliar campaigns.

| Campaign | Rows |
|---|---:|
| FinOps Workshop | 419 |
| Retail Transformation | 413 |
| Manufacturing Analytics | 405 |
| Q1 Enterprise ABM | 392 |
| AI Readiness Assessment | 390 |
| Data Platform Webinar | 382 |
| Cloud Modernization | 378 |
| Security & Compliance | 367 |
| Partner Referral | 354 |

The demo trims acquisition sources without validating them. Keep source separate from
campaign when grouping leads.

## Dates

The profile tried year-first timestamps with hyphens or slashes and seconds,
day–abbreviated month–year with hours and minutes, slash dates in both day/month
orders with 24-hour or AM/PM times, ISO dates and hyphenated numeric dates in
both day/month orders. Count distinct successful interpretations per value.

| Creation date result | Rows |
|---|---:|
| One interpretation | 3,475 |
| Two interpretations | 9 |
| No valid interpretation | 16 |

All 1,168 populated conversion timestamps parsed. In 19 rows conversion
preceded every plausible creation time. Another check found 13 rows with
creation dates after 2026-12-22. Use an explicit as-of date for repeatable
validation. Source timestamps lack offsets. Document the timezone assumption
before converting to UTC.

Quarantine ambiguous, invalid or future creation dates. Flag inconsistent
conversion dates separately. Quality checks can overlap, so adding issue
counts would overstate rejected rows.

## Company conversion

| Company reference | Conversion date | Rows | Initial treatment |
|---|---|---:|---|
| Absent | Absent | 2,307 | Unconverted |
| Present | Present | 1,168 | Validate date and company match |
| Present | Absent | 25 | Incomplete conversion |
| Absent | Present | 0 | Incomplete conversion |

The 33.37% with both fields populated measures completeness. A campaign
conversion rate requires validated, deduplicated leads and a company lookup.

Of 1,193 populated references, 1,177 were 11-digit strings representing
1,173 distinct values. The remaining 16 had other formats. Among the 11-digit
rows, 1,172 started with 30 and five with 00. Only 101 passed the exploratory
CUIT checksum. The workbook does not specify the key contract.

### Agreed modeling decisions

- Treat the reference as a synthetic CUIT-style business key. Preserve leading
  zeros and match to unique `companies.cuit`, retaining an internal company
  surrogate key. Keep checksum failures diagnostic pending screener clarification.
- Seed the B2B generator deterministically with selected plausible references.
  Reserve known unmatched and late-arriving cases. Generating every referenced
  company would conceal broken links.
- Count a lead once when it has a valid conversion timestamp at or after
  creation, within the reporting cutoff, and a matching company. Retry unresolved
  references when companies arrive. Keep malformed conversions distinguishable
  from genuinely unconverted leads.
- Keep a global customer master with a `company_customers` bridge. Marketing
  attribution needs no end-customer email join. The workbook cannot establish
  whether customer document numbers are globally unique.

### Implemented demo policy and results

Run `uv run --locked --env-file .env python -m toptal_de.marketing` after
the B2B load. Dates without a timezone are interpreted as UTC. The default
cutoff is 2026-12-22 inclusive. Exact duplicate rows are counted separately.
Only the first applicable rejection reason is recorded, in this order.

| Rule | Rejected rows |
|---|---:|
| Missing or conflicting lead identity | 65 |
| Invalid email syntax | 39 |
| Missing, ambiguous, invalid or future creation date | 38 |

The supplied snapshot had 3,500 rows, 0 exact duplicates, 142 rejects and
3,358 unique accepted leads across nine campaigns. Of those accepted, 121
had audited corrections. Unknown countries remained null for 17 leads.
Company and contact names are not required for this demo.

Divide converted leads by all accepted leads per campaign. After the B2B
change batch, 1,100 were converted, 2,209 unconverted, 49 had invalid
conversion details and none were pending. The latter two statuses remain
in the denominator. The demo recognizes synthetic references matching
30 followed by nine digits. This convention is specific to the generator.
Use the company version at conversion or the earliest observed version
for earlier dates.

A changed workbook, reporting cutoff or company/country lookup fingerprint
triggers full revalidation. The accepted snapshot replaces current membership,
including deleting leads absent or rejected in a later snapshot. Campaign
keys remain stable. Only supply complete exports. Empty workbooks and
unexpected headers abort the transaction. An unchanged replay skips loading.

The local raw and staging tables hold the latest snapshot. Quarantine retains
the original payload, workbook digest, sheet, row and run metadata. Correction
history links to audit steps by step ID. Keep the DuckDB file private.
