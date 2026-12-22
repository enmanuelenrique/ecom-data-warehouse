# Toptal assignment — official requirements (sanitized)

Source: original assignment text supplied by the candidate. Preserved as provided except for the private repository URL and login details. The other handoff files contain proposals, not additional official requirements.

Task: DE|ETL|Toptal-Logs 2026
Est. time/effort:
15 hours

GitLab Repository
Please use the private repository to version control your code.
[Repository URL and login details omitted from this handoff. Use the private repository supplied by Toptal and authenticate locally.]

Task Description
Expected delivery time: 7 days



Task Scope and Expectations
The purpose of this task is to design and implement a functional, production-oriented data warehouse/data store ETL/ELT solution for a real-life B2B e-commerce scenario.
The client has allocated a maximum budget of 15 engineering hours for this assignment.
You should approach the assignment as you would a real client engagement: prioritize the most important requirements, make appropriate technical decisions, communicate trade-offs, and deliver the strongest solution possible within the available budget.
The solution should satisfy the minimum functional requirements and demonstrate the engineering practices required to operate it reliably.
Enterprise-scale infrastructure, paid cloud services, high availability, disaster recovery, or full production deployment automation are not required.
We seek to assess your proficiency in these areas:
Establishing a proper and reproducible project infrastructure;
Data modeling and analytical datastore design;
ETL/ELT architecture and implementation;
Incremental and idempotent data processing;
Data quality handling;
Failure recovery and restartability;
Data reconciliation and observability;
Handling moderately large datasets efficiently;
Making and documenting appropriate engineering trade-offs;
Effectively utilizing your preferred frameworks, libraries, and tools.


Tooling and Communication
You may choose the technologies, frameworks, databases, ETL/ELT tools, and programming languages you consider appropriate for the solution, including, but not limited to, AI-assisted development tools.

However:

Your proposed technology stack and overall implementation approach must be aligned with the screener before significant implementation work begins and must be documented accordingly.
You are expected to keep the screener appropriately informed of your progress during the assignment, particularly regarding:
major architectural decisions;
meaningful changes to the agreed approach;
significant blockers;
scope decisions or trade-offs caused by the available budget.
All engineering time spent on the assignment must be recorded using TopTracker.
Once the 15-hour client budget has been reached, development must stop unless additional hours are explicitly approved by the screener.
If additional effort is required to complete the agreed minimum scope, the candidate is expected to communicate this before exceeding the budget, explain what remains, estimate the additional effort required, and request approval for additional hours.

If some items cannot be completed within the available budget, clearly document:
what remains incomplete;
what you prioritized and why;
what you would implement next with additional budget;
any significant technical trade-offs or shortcuts taken.
The purpose of time tracking is to validate the client effort budget. Time-tracking activity itself is not used as an engineering performance metric.



Task Details
You need to design and implement a data warehouse/data store ETL/ELT system to manage data for a B2B e-commerce platform.

The system has three defined data sources:

B2B platform database;
Web server log data;
Marketing lead spreadsheet.
The target datastore will serve as the analytical foundation for business reporting.



B2B platform
Companies may have many end Customers.

The B2B platform allows Companies to buy Products from qualified Suppliers and sell them to end Customers.

End Customers are people identified by:

document number;
full name;
date of birth.
Companies are identified by:

CUIT number, which is unique;
company name.
Suppliers are a specialized type of company and expose a list of Products and default prices.

Each Company can define its own price list/catalog using Products from multiple Suppliers.

Companies can place Orders through the platform and indicate which end Customer should receive the goods.

The source database should contain, at minimum:

Companies;
Customers;
Suppliers;
Products;
Company catalogs/pricing;
Orders;
Order items.
The generated dataset should represent a realistic relational B2B transactional system.

Source records may change after their initial creation.

Examples include:

customer information being updated;
company names changing;
product attributes or prices changing;
products becoming inactive;
order statuses changing;
orders being cancelled;
supplier/product relationships changing.
After the initial load, the solution should process new or changed source records incrementally whenever practical.

A complete truncate-and-reload process for every execution does not satisfy the incremental-processing requirement.



Weblog Data
Clients access the B2B website from different devices and geographic locations.

The source data follows the Apache combined log format:

LogFormat "%h %l %u %t \"%r\" %>s %b \"%{Referer

}i\" \"%{User-agent}i\"" combined

Where:

%h is the remote host/client IP;
%l is the identity determined by ident;
%u is the username determined by HTTP authentication;
%t is the time the request was received;
%r is the request line from the client;
%>s is the HTTP status code returned;
%b is the response size;
Referer is the HTTP Referer header;
User-agent is the browser/device identification string.
For this project, the most relevant values are:

client IP;
username;
timestamp;
user-agent.
Other values may be ignored if they are not required by your solution.

The weblog data must be generated by a script written in a language of your choice.

The generator should be configurable and capable of producing different dataset sizes.

For the assignment demonstration, generate approximately:

500,000 weblog records

The generated data should include realistic data-quality and operational scenarios such as:

duplicated log entries;
malformed log lines;
missing usernames;
invalid timestamps;
unknown or unusual user-agent values;
multiple IP addresses associated with the same authenticated user;
late-arriving events.
Reprocessing the same weblog source must not create duplicate facts in the target datastore.

You are not expected to use paid cloud infrastructure or unusually powerful hardware to complete this assignment.



Marketing Lead Spreadsheet
A marketing lead spreadsheet will be provided as part of the assignment.

The spreadsheet contains intentionally imperfect data representative of a real-world source system.

The candidate should not assume that all records are valid, unique, complete, or consistently formatted.

The dataset may contain issues such as:

duplicate records;
missing required values;
malformed values;
inconsistent date representations;
invalid dates;
future dates;
whitespace and casing inconsistencies;
inconsistent country representations;
malformed email addresses;
inconsistent campaign values;
invalid references to entities in the B2B platform;
unexpected values or formatting.
The ETL/ELT process should:

identify data-quality problems;
validate incoming records;
normalize values when correction can be performed safely;
prevent invalid records from silently entering the analytical datastore;
preserve rejected or problematic records for investigation;
record why records were rejected or corrected;
expose basic data-quality metrics for the load.
The candidate should document the validation rules and assumptions applied to the marketing source.



Target Datastore
Design an analytical datastore appropriate for the reporting requirements.

You may choose a relational or non-relational solution, but you must explain why the selected technology and data model are appropriate.

The analytical model should clearly distinguish business data from technical/audit metadata.

Where appropriate, the model should represent concepts such as:

sales;
orders;
products;
suppliers;
customers;
companies;
user/device activity;
geography;
marketing leads and campaigns.
Historical changes to relevant business attributes should be handled intentionally.

At least one historical dimension should demonstrate preservation of historical state, for example through an SCD Type 2 approach or an equivalent design.



ETL/ELT Requirements
The ETL/ELT process must:

Perform the initial load of the target datastore.
Support subsequent incremental processing.
Be idempotent where appropriate.
Be restartable if a job or sub-job fails.
Avoid corrupting or duplicating previously loaded data after restart.
Handle erroneous or malformed input data.
Preserve rejected/problematic records for investigation.
Track ETL/ELT execution metadata.
Transform raw data into a readable analytical format suitable for reporting.
Demonstrate an approach suitable for processing larger datasets.
Provide sufficient logging or metrics to understand what happened during each execution.
Provide basic source-to-target reconciliation.
At minimum, execution metadata should make it possible to determine information such as:

pipeline/run identifier;
source or processing step;
start time;
finish time;
execution status;
records read;
records written;
records rejected;
processing watermark or equivalent incremental marker;
relevant error information.


Failure and Restart Scenario
Your implementation should demonstrate restartability.

Assume that one of the ETL/ELT stages fails after some previous stages have completed successfully.

The solution should allow the pipeline to be executed again without:

duplicating successfully processed records;
corrupting existing target data;
unnecessarily rebuilding the complete datastore.
As part of the demonstration or documentation, explain how the solution behaves when execution is interrupted during processing and then restarted.



Late-Arriving and Changed Data
The solution should intentionally address late-arriving and changing source data.

Examples include:

weblog events arriving after the processing period in which they originally occurred;
source records being updated after their initial ingestion;
references becoming available after dependent records have already arrived.
The candidate should explain the strategy used to handle these scenarios.



Data Quality and Reconciliation
The solution should include explicit data-quality rules.

Examples may include:

invalid identifiers;
negative or impossible monetary values;
invalid timestamps;
malformed email addresses;
invalid entity references;
inconsistent country information;
invalid order relationships.
Invalid records should not silently disappear.

Where appropriate, problematic records should be placed in a quarantine/rejected-record area that preserves:

source;
original or relevant source payload;
error reason;
load/run identifier;
processing timestamp.
The solution should also provide basic reconciliation showing that the source input and processed output can be accounted for.

For example:

total source rows;
accepted rows;
rejected rows;
inserted rows;
updated rows.
For transactional data, appropriate business-level reconciliation should also be considered.



Reporting Requirements
The target datastore should support the following reports:

Top 5 device categories used by authenticated B2B clients.
Top 10 products sold in the country generating the highest authenticated website activity.
Monthly gross sales for the rolling last 12 months.
Monthly revenue by supplier.
Customer/lead conversion rate by marketing campaign.
Active B2B companies with no orders during the last 90 days.
For terms that may be open to interpretation, such as:

active company;
popular product;
device category;
conversion;
define and document your assumptions.

Report #2 requires correlation between web activity/geography and transactional sales data. Your solution should document how this relationship is established.



Scalability Expectations
The assignment should run on a normal development machine without requiring paid cloud infrastructure.

The objective is not to benchmark hardware.

Instead, the implementation should demonstrate engineering approaches that would remain appropriate as data volume grows.

Depending on your selected technologies, this may include:

incremental processing;
batching or chunking;
partitioning;
efficient bulk database operations;
appropriate indexing;
avoiding unnecessary full reloads;
avoiding unnecessary full-memory processing.
In the documentation, briefly explain:

how the solution would behave at significantly larger scale;
where you expect the first bottlenecks to appear;
what architectural or implementation changes you would consider if weblog volume increased to tens or hundreds of millions of records per day.


Project Infrastructure
The solution should be reasonably easy for another engineer to reproduce locally.

Where practical, the entire project should be executable using a small number of documented commands.

Examples may include approaches such as:

docker compose up

or:

make setup

make run

These examples are illustrative only and do not prescribe any specific technology.

The candidate may choose the most appropriate approach.



Testing
The submission should contain automated tests covering important parts of the solution.

At minimum, demonstrate:

one transformation or business-rule test;
one data-quality validation test;
one idempotency, incremental-processing, or restartability test.
Additional testing may be implemented at the candidate's discretion based on the available client budget.



Deliverables
Please provide:

Complete project source code.
Infrastructure/environment configuration required to run the project.
Data generator for the B2B source data.
Data generator for the weblog source.
Database schemas and/or migrations.
ETL/ELT implementation.
Automated tests.
Queries or equivalent implementation for the required reports.
Architecture diagram.
Toptracker report(s).
README/documentation containing:
architecture overview;
selected technology stack and rationale;
data model;
assumptions;
incremental-processing strategy;
idempotency/restart strategy;
data-quality approach;
reconciliation approach;
scalability considerations;
important technical trade-offs;
known limitations;
incomplete items, if applicable;
recommended next steps if additional client budget were available.


Milestones and Task Delivery
The client budget for this assignment is 15 engineering hours.
All engineering time must be recorded using TopTracker.
The deadline to submit the project is 7 calendar days from the moment you receive the project requirements.
The 7-day delivery window does not increase the 15-hour engineering budget.
Once 15 hours have been reached in TopTracker, stop development unless additional hours have been explicitly approved by the screener. If additional effort is required to complete the agreed minimum scope, request approval before exceeding the approved budget.
The candidate is responsible for aligning the initial implementation approach with the screener and keeping the screener reasonably informed of meaningful progress, blockers, or major scope decisions.
If you schedule your final interview after the 7-day deadline, make sure all project code and required materials are submitted to the private repository before the deadline.
Everything submitted after the deadline will not be taken into consideration.
To ensure sufficient review time, commit all code and documents at least 6 hours before the final interview.
Submissions after this cutoff will not be considered.
Work performed beyond the approved client budget without prior approval will not be considered.


Short Project Video
After completing the assignment, provide a short video demonstrating the solution.

The goal is not to produce a polished presentation, but to demonstrate how you would provide a concise technical walkthrough to a client or engineering team.

The video should briefly show:

the solution architecture;
how the project is executed;
the ETL/ELT pipeline running;
important data-quality/restart behavior;
example reporting output;
major implementation decisions or limitations.
Please keep the video concise.

Time spent recording the final demonstration video does not count against the 15-hour engineering budget.



Final Interview
During the final interview, you should be prepared to:

explain your architecture and technical decisions;
explain how the 15-hour client budget was allocated;
discuss trade-offs and unfinished items;
demonstrate incremental or repeated execution;
explain how failure/restart scenarios are handled;
discuss how the solution would evolve at a significantly larger scale.
Please join the meeting room on time. If you miss your interview without prior notice, your application will be paused for six months.
