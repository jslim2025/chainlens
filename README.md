# ChainLens

A fault-tolerant Ethereum ingestion pipeline. It follows the chain's **finalized** blocks, loads blocks and
transactions into PostgreSQL exactly once, survives crashes without gaps, and shows its progress on a live dashboard.

![ChainLens demo: live ingestion, Ctrl+C, restart resuming from the checkpoint, dashboard lag dropping](docs/demo.gif)

## Highlights

- **Live ingestion of finalized blocks.** It polls `eth_getBlockByNumber("finalized")` every 30 s and ingests the gap, so reorgs can't affect it.
- **Crash-safe and gap-free.** Each block, its transactions and the checkpoint commit in **one** transaction. After a crash or Ctrl+C it resumes at `checkpoint + 1`. Tested by killing and restarting the pipeline, then checking `COUNT(*) = MAX − MIN + 1` by hand.
- **Idempotent writes.** Re-running any block range creates no duplicates (`ON CONFLICT DO NOTHING`), and the checkpoint can only move forward.
- **About 2× faster ingestion** from parallel RPC fetching (3.2 → 6.2–7.3 blocks/s, cold runs), while inserts stay strictly in order.
- **Measured, not guessed.** A profiler showed 91% of time was RPC latency, which decided what to optimise; a benchmark harness found and excluded provider-side caching from the results.

## Architecture

```mermaid
flowchart LR
    RPC["Ethereum RPC (Alchemy)"]
    subgraph PIPE["Ingestion pipeline: app.py"]
        POLL["Poll finalized height<br/>every 30 s"]
        FETCH["Fetch blocks in parallel<br/>8 worker threads"]
        INSERT["Insert in block order<br/>main thread, 1 txn per block"]
    end
    subgraph PG["PostgreSQL"]
        BLOCKS[("blocks")]
        TXS[("transactions")]
        CKPT[("ingestion_checkpoint")]
    end
    DASH["Streamlit dashboard<br/>port 8501"]

    RPC --> POLL
    POLL --> FETCH
    RPC --> FETCH
    FETCH --> INSERT
    INSERT --> BLOCKS
    INSERT --> TXS
    INSERT --> CKPT
    BLOCKS --> DASH
    CKPT --> DASH
    RPC -.->|finalized height, for lag| DASH
```

### How one polling cycle works

1. Ask the RPC for the latest **finalized** block number `F`.
2. Read the checkpoint `C` (the last block that was fully committed). On the very first run, start at `F − 100`.
3. If `C + 1 > F`, nothing new is finalized yet, so sleep.
4. Otherwise ingest `C + 1 … F`:
   - **Fetch in parallel.** `ThreadPoolExecutor.map` fetches up to 8 blocks at once, in chunks of 50. Results come back **in block order**, even when the requests finish out of order.
   - **Insert sequentially.** For each block, the main thread runs one database transaction: insert the block, insert its transactions, advance the checkpoint. Commit.
5. Sleep 30 s and repeat. (Finalized moves about 32 blocks every 6.4 minutes.)

Only the main thread touches the database, through a single connection, so the checkpoint always covers a
contiguous range with no gaps.

## Results

Benchmark: 200 fixed historical blocks, empty tables, separate bench database. Full data in [docs/metrics.md](docs/metrics.md).

| Version | Blocks/s | Tx/s | Notes |
|---|---|---|---|
| Sequential baseline | 3.18 | 766 | 1 RPC call + 1 commit per block |
| + reused HTTP connection | 3.29 | 792 | +3.5%, within noise |
| + parallel fetch (8 workers) | **6.18–7.29** | **1,487–1,754** | **about 2×**, cold runs |

Where the time went (sequential, profiled): **RPC 91%**, DB insert 7%, transform 2%. Speeding up the database
could have saved at most about 7%, so the work went into overlapping RPC calls instead.

**A benchmarking pitfall found along the way:** repeated runs over the same block range got 3–4× faster *with no
code change*, because the RPC provider caches recently requested blocks. Re-running the old sequential code as a
control confirmed it (3.17 → 11.5 blocks/s between runs). Only cold runs are compared above.

For scale: Ethereum produces one block every 12 s, so even the baseline ingests about 38× faster than the chain grows.

## Reliability

| Failure | What happens |
|---|---|
| Crash / Ctrl+C mid-block | That block's transaction rolls back; restart resumes at `checkpoint + 1` |
| Same range ingested twice | No duplicates (`ON CONFLICT DO NOTHING`); checkpoint never moves backwards |
| RPC timeout, connection error, HTTP 429 / 5xx | Retried up to 5 times with exponential backoff (1, 2, 4, 8 s) |
| Other HTTP 4xx, JSON-RPC error | Fails immediately with a clear message (retrying wouldn't help) |
| RPC hangs | 5 s connect / 30 s read timeout instead of waiting forever |
| Pipeline dies | Dashboard lag keeps growing (lag is read from the RPC, not the DB) |

## Design decisions

The full reasoning is in [docs/decisons.md](docs/decisons.md). The key ones:

- **Finalized blocks, not the latest block.** Data lags by about 13 minutes, but a reorg can never invalidate what's stored, so there's no reorg-handling code.
- **Checkpoint per block, in the same transaction as the data.** The checkpoint can never point past data that isn't there. Batching commits was considered and rejected: the DB is only about 7% of the time.
- **Parallel fetch, sequential insert.** Network waits overlap; ordering and the single DB connection stay simple. One shared `requests.Session` reuses connections (pool of 10, so at most 10 workers).
- **Separate reader connection in autocommit mode.** Read-only queries never leave a transaction open ("idle in transaction"), which would otherwise hold locks and block schema migrations.
- **PostgreSQL over DuckDB.** Incremental writes, constraints and concurrent readers matter more here than large analytical scans.
- **ELT.** Store minimally transformed raw data now; model it later (dbt is planned).

## Running it

**Prerequisites:** Docker, [uv](https://docs.astral.sh/uv/), and an Ethereum RPC endpoint (for example a free Alchemy key).

```bash
cp .env.example .env          # then fill in your RPC URL and a Postgres password
docker compose up -d --build  # starts Postgres (runs db/migrations on first start) and the dashboard
uv sync
uv run python -m chainlens.app
```

- Dashboard: <http://localhost:8501>
- Benchmark: `uv run python -m chainlens.bench` (uses a separate `<db>_bench` database, never your live data). Add `--profile` for the RPC/transform/DB time split.
- Check for gaps (manual; the pipeline doesn't run this itself yet):
  ```sql
  SELECT COUNT(*), MAX(block_number) - MIN(block_number) + 1 AS expected FROM blocks;
  ```

Migrations in `db/migrations/` run automatically only on a **fresh** Postgres volume. On an existing volume, apply
new ones by hand, for example:
`docker exec -i chainlens-postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < db/migrations/003_dashboard_support.sql`

## Project layout

```text
src/chainlens/
  app.py              ingestion loop: poll finalized, parallel fetch, ordered insert
  bench.py            benchmark + profiler (separate bench database)
  dashboard.py        Streamlit dashboard
  ethereum/client.py  JSON-RPC client: session reuse, timeout, retry with backoff
  extract/extract.py  block/transaction extraction, hex → int
  db/postgresLoader.py  atomic block + transactions + checkpoint write
  db/postgresRepo.py    read-side queries (checkpoint, latest block)
db/migrations/        schema (001), checkpoint table (002), ingested_at + index (003)
docs/                 decisions, metrics, backlog
```

## Limitations and what's next

- Benchmarks reuse one block range, so only the first run of each is cold; per-run fresh ranges are planned.
- Each fetch chunk waits for its slowest block; a sliding window would keep all workers busy.
- No migration tool yet; existing databases are migrated by hand.
- No automatic data-quality check yet: gaps and checkpoint consistency are checked by hand with SQL.
- Not yet: dbt models and tests, FastAPI endpoints.

Full list: [docs/backlog.md](docs/backlog.md).
