# ChainLens

## Project Goal

Build a blockchain analytics/data platform that demonstrates both backend engineering and data engineering skills.

The main objective is not to use as many technologies as possible. It is to show that you can design, build, debug, measure, and explain a real system.

## Core Architecture

```text
Blockchain API / RPC
        ↓
Python ingestion
        ↓
PostgreSQL
        ↓
dbt transformations
        ↓
Analytics tables
        ↓
FastAPI REST API
```

Later, only if there is a clear reason to add them:

- Airflow or Dagster
- Redis
- AWS
- Dashboard

## What the Project Should Demonstrate

- Backend APIs
- SQL and relational database design
- Data ingestion
- Incremental ELT pipelines
- Data modelling
- Data quality
- Reliability and failure handling
- Dockerized development
- Engineering tradeoffs
- Performance measurement

## Technology Priority

1. SQL
2. PostgreSQL
3. Python
4. Docker
5. FastAPI
6. dbt
7. Git / GitHub Actions
8. Airflow or Dagster
9. AWS

Optional:

- Redis

Do not rush into Spark, Kafka, or Kubernetes unless the project genuinely needs them.

> Fewer technologies used deeply are better than many technologies added only for resume keywords.

## MVP Scope

Build the first resume-ready version around:

```text
Ethereum RPC/API
      ↓
Python ingestion
      ↓
PostgreSQL
      ↓
dbt
      ↓
Analytics tables
      ↓
FastAPI
```

The MVP should include:

- Ingest real blockchain transaction data
- PostgreSQL schema
- Incremental ingestion
- Deduplication / idempotency
- Several non-trivial SQL or dbt transformations
- dbt data-quality tests
- 3–5 useful FastAPI endpoints
- Docker Compose
- Basic unit/integration testing
- Clear README with architecture diagram

## Data Model Ideas

Possible source tables:

```text
blocks
transactions
addresses
token_transfers
```

Possible analytics models:

```text
wallet_daily_activity
token_daily_volume
wallet_counterparties
network_daily_metrics
```

Questions to think about:

- What is the natural primary key?
- How are duplicate transactions prevented?
- What belongs in a separate table?
- Should raw source data be preserved?
- Which transformations belong in dbt?
- Which queries need indexes?
- How should timestamps be represented?
- What happens if the upstream schema changes?

## Incremental Ingestion

Do not reload all historical data every run.

Example:

```text
Last processed block: 23,450,000

Next run:
23,450,001 → 23,452,000
```

Persist a checkpoint or high-water mark and only advance it after successful processing.

## Idempotency

Pipeline reruns should not create duplicate data.

Possible mechanisms:

- Primary keys
- Unique constraints
- Upserts
- Checkpoints

You should be able to explain:

> Retrying a failed batch does not duplicate previously ingested records.

## Failure Handling

Design for failures such as:

- RPC/API timeout
- Rate limiting
- Malformed responses
- PostgreSQL unavailable
- One block failing in a batch
- Partial batch success
- dbt transformation failure

At minimum:

- Retry with sensible limits
- Log useful errors
- Do not advance checkpoints past unsuccessful work
- Make failed runs safe to retry

## Data Quality

Example dbt tests:

```text
tx_hash → unique + not_null
block_number → not_null
value → valid range
from_address → valid format
```

Possible business-level checks:

- Processed blocks should be sequential
- Daily transaction counts should not unexpectedly drop to zero
- Relationships between source tables should remain valid

## Project Evolution

A good project story could be:

### V1

```text
RPC → Python → PostgreSQL
```

### V2

Add incremental ingestion.

### V3

Add dbt models and tests.

### V4

Measure slow queries and improve them with indexes or better modelling.

### V5

Expose analytics using FastAPI.

### V6

Add orchestration, caching, or cloud deployment only if justified.

## Resume Strategy

ChainLens should be the flagship project for backend + data engineering applications.

Strong resume bullets should contain measurable outcomes rather than only technology names.

Example structure:

> Built an incremental Python pipeline ingesting X blockchain transactions into PostgreSQL, created Y dbt models with Z data-quality tests, and reduced wallet-query latency from A ms to B ms through indexing.

Only use numbers you actually measured.

## Main Principle

For every major feature or technology, be able to answer:

1. What problem does this solve?
2. Why did I choose this approach?
3. What alternatives did I consider?
4. What tradeoff did I make?
5. Can I measure its impact?

The strongest signal is not the technology stack. It is showing that you can reason about and own the system.
