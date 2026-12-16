# Backlog

Things deliberately left out of v1 (deadline 2026-12-16), with the reason they came up.
v1 scope itself is tracked in the checklist; this is for later sprints.

## Reliability
- [x] **Timeout + retry/backoff in `EthereumClient.rpc_call`** *(done 2026-12-13)*: there's no timeout today, so a hung request hangs the pipeline. A JSON-RPC `"error"` response raises `KeyError` on `["result"]`; check for `"error"` and raise a clear exception instead.
- [x] **`autocommit=True` on `postgresRepo`** *(done 2026-12-13, db8326f; loader too)*: the reader sits "idle in transaction" holding locks on `blocks`, which blocks `ALTER TABLE` (migration 003 needed `app.py` stopped).
- [x] **Close the loader connection** *(done 2026-12-13, 64d1224; both connections, in `finally`)* on shutdown (`KeyboardInterrupt` handler).
- [ ] **Reconnect when Postgres restarts** instead of crashing.

## Performance
- [x] **Reuse one HTTP connection (`requests.Session`)**: each `requests.post` opens a new TCP+TLS connection to Alchemy. Separate commit, then re-bench the same range to measure it. *(done 2026-12-13, ff8bcb8: +3.5%, within noise; see metrics.md)*
- [x] **Parallel/batched RPC fetches**: profile shows RPC = 91% of time (~300 ms/block). Fetch concurrently, insert in order so the checkpoint stays gap-free. Re-bench with the same range. *(done 2026-12-15, 0f10f25: about 2× cold-vs-cold; see metrics.md)*
- [ ] **Benchmark on fresh block ranges per run**: Alchemy caches repeated requests, so runs 2–3 over the same range measure the cache, not the code (found 2026-12-16). Compare on tx/s across ranges.
- [ ] **Keep the fetch pipeline full across chunks**: today each chunk waits for its slowest block before the next is submitted. Submit the next chunk early, or use a bounded sliding window.
- [ ] **Tune `MAX_WORKERS`** (4 / 8 / 10) once benchmarks are cache-free; stay at or below 10 (the `requests` connection pool size).
- [ ] Commit every N blocks instead of every block: low value (DB is only ~7% of time); only revisit if the profile changes.
- [ ] `COPY` instead of `executemany` for transactions: same caveat.

## Data model
- [ ] **Add `block_number` to `transactions`** (denormalise): the extractor already keeps `blockNumber`, but `_transactions_to_rows` doesn't insert it. Lets dashboard/analytics queries filter recent transactions without joining `blocks`.
- [ ] Index `blocks.ingested_at` if the dashboard's ingestion-rate query gets slow.
- [ ] Store more block fields (`gas_used`, `base_fee_per_gas`, `miner`) for richer analytics.

## Ops / monitoring
- [ ] **Proper migration tool** (dbmate / Alembic / Flyway): today migrations only auto-run on a brand-new volume (`docker-entrypoint-initdb.d`) and existing DBs are migrated by hand.
- [ ] **Store finalized height in the DB each poll** for lag history and a lag-over-time chart. v1 asks the RPC from the dashboard instead (simpler, and lag stays honest if the pipeline dies). Pair it with a "last updated" heartbeat.
- [ ] Run `app.py` as a Docker Compose service so `docker compose up` starts everything.

## Analytics (V3+ in `chainlens.md`)
- [ ] **dbt models**: `network_daily_metrics`, `wallet_daily_activity`, etc., plus dbt tests. The dashboard can then read modelled tables instead of raw ones.
- [ ] FastAPI endpoints (3–5) over the analytics tables.

## Data quality
- [ ] **Automatic consistency check** at `app.py` startup (or as a dbt test): no gaps between MIN(block_number) and the checkpoint, and checkpoint <= MAX(block_number). Refuse to start and print the gap ranges (LEAD window query) if it fails. Today this is a manual SQL check.

## Testing
- [ ] Unit tests for `Extractor` transforms (hex → int, missing fields).
- [ ] Integration test: ingest a range twice, so no duplicates; kill mid-run and resume, so `COUNT = MAX − MIN + 1`.
