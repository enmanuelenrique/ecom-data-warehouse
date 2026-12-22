# PostgreSQL transactional source

Run `make up` and then `make init-source` from the repository root.
The [ordered SQL scripts](../sql/source/) use the configured PostgreSQL
database and create objects in the `b2b` schema. The scripts stop on the
first SQL error and roll back the initialization transaction. They do not
seed data or migrate existing definitions.

## Relationships

```mermaid
erDiagram
    companies ||--o| suppliers : "can supply"
    companies ||--o{ platform_users : has
    companies ||--o{ company_customers : serves
    customers ||--o{ company_customers : joins
    company_customers ||--o{ orders : receives
    suppliers ||--o{ supplier_products : offers
    products ||--o{ supplier_products : identifies
    companies ||--o{ company_catalog : prices
    supplier_products ||--o{ company_catalog : supplies
    orders ||--o{ order_items : contains
    company_catalog ||--o{ order_items : supplies
```

## Grain and keys

| Table | One row per | Primary key | Other rules |
|---|---|---|---|
| companies | Registered company | company_id | Unique 11-digit CUIT stored as text |
| suppliers | Company with a supplier role | supplier_id | Also references companies.company_id |
| platform_users | Platform account | user_id | Unique username maps weblog events to a company |
| customers | Person | customer_id | Document number assumed globally unique in synthetic data |
| company_customers | Company and customer association | company_id, customer_id | One person can have multiple associations |
| products | Product | product_id | Unique SKU independent of supplier |
| supplier_products | Supplier offer | supplier_id, product_id | Current default price |
| company_catalog | Company listing of a supplier offer | company_id, supplier_id, product_id | Current selling price |
| orders | Customer order | order_id | Company and customer must form an existing association |
| order_items | Order line | order_item_id | Order and catalog listing must belong to the same company |

The extra unique key on orders (order_id, company_id) allows a composite
foreign key from order_items. The second composite reference includes the
company, supplier and product. Together they prevent using another company's
catalog on an order. Foreign keys check existence. The generator must also
check active status and create at least one line per order.

## Business assumptions

- A company can buy and supply. Disabling its supplier role leaves its buyer
  role intact. An eligible supplier needs both active flags.
- The [marketing profile](marketing_data_profile.md) explains the proposed
  CUIT join. The database enforces length and digits only. Country codes
  require two uppercase letters and still need validation against a code list.
- Prices use NUMERIC(18,2) in one assumed currency (USD). Zero prices and
  below-cost sales are allowed. Quantities must be positive integers.
- Capture both prices at purchase. Gross sales equal quantity times
  selling_unit_price. Supplier revenue assumes the supplier charges the
  captured supplier_unit_price times quantity. Changing a listing leaves
  historical prices intact. Direct edits to order lines remain possible.
- Proposed reports include CONFIRMED, SHIPPED and DELIVERED orders and exclude
  PENDING and CANCELLED orders. PostgreSQL checks the five status values only.
  Use shipping_country_code for country-level comparison with web activity.

## Change tracking

Use ordered_at for the business event and created_at for source insertion.
All ten tables have TIMESTAMPTZ columns with insertion defaults. Use UTC for
extraction. Every writer must explicitly advance updated_at on meaningful
updates, including cancellations. There are no timestamp triggers or extra
secondary indexes. Primary and unique constraints create their own indexes.

Incremental extraction should order by updated_at and the full primary key,
allow for late commits with overlap and replay-safe merges, and propagate
header changes to existing sales lines. Timestamps alone cannot guarantee
commit order. Polling can miss intermediate versions and hard deletes.
Use inactive flags and cancellation status for supported lifecycle changes.
