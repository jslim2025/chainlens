# Metrics

## Ingestion benchmark

Fixed historical block range, empty tables before each run, median of N runs.
Runs against a separate `<POSTGRES_DB>_bench` database, so live data is never touched.

Run: `uv run python -m chainlens.bench`

| Date | Commit | Blocks | Runs | Blocks/s | Tx/s | Change |
|---|---|---|---|---|---|---|
| 2026-12-12 | 47c6b36 | 25900000..25900199 | 3 | 3.18 | 766 | Baseline: sequential, 1 RPC call + 1 commit per block |
| 2026-12-13 | ff8bcb8 | 25900000..25900199 | 3 | 3.29 | 792 | Reuse one HTTP connection (`requests.Session`): +3.5%, within run-to-run noise |
| 2026-12-15 | 0f10f25 | 25900000..25900199 | 3+3 | see below | see below | Parallel fetch: `ThreadPoolExecutor.map`, 8 workers, chunks of 50, inserts stay in order on the main thread |

Raw runs (baseline): 67.7s, 62.4s, 62.9s.
Raw runs (Session): 60.3s, 60.8s, 65.1s.

### Parallel fetch, and the caching problem

All results in blocks/s. Run 1 of each bench is the **cold** run; runs 2–3 repeat the same 200 blocks.

| Bench | Code | Run 1 (cold) | Run 2 | Run 3 |
|---|---|---|---|---|
| 2026-12-15 #1 | parallel (uncommitted, same code as 0f10f25) | **6.18** | 5.30 | 10.07 |
| 2026-12-15 #2 | parallel (0f10f25) | **7.29** | 11.49 | 11.99 |
| 2026-12-16 | sequential (e54bfe0 code, re-run as a control) | **3.17** | 11.37 | 11.72 |

**Finding:** the sequential control jumped from 3.17 to about 11.5 blocks/s between runs with no code change.
Alchemy appears to cache recently requested blocks, so repeated runs over the same range measure the provider's
cache, not the pipeline. Only cold runs are comparable.

**Result (cold vs cold):** sequential 3.17–3.18 blocks/s → parallel 6.18–7.29 blocks/s, **about 2× (1.9–2.3×)**.

**Why not 8× with 8 workers:** each chunk waits for its slowest block before the next chunk is submitted, and
inserts are still one at a time on the main thread.

**Bench fix needed (v1.1):** use a fresh, non-overlapping block range for every run (and compare on tx/s, since
different ranges have different block sizes), so no run is served from cache.

## Time breakdown

Run: `uv run python -m chainlens.bench --profile` (single sequential pass, same range)

| Date | Commit | Phase | Time | Per block | Share |
|---|---|---|---|---|---|
| 2026-12-12 | 47c6b36 | RPC fetch | 60.3s | ~300 ms | 91.0% |
| | | Transform | 1.2s | ~6 ms | 1.8% |
| | | DB insert | 4.8s | ~24 ms | 7.2% |
| | | **Total** | **66.3s** | **~330 ms** | 3.02 blocks/s, 726 tx/s |
| 2026-12-13 | ff8bcb8 | RPC fetch | 49.2s | ~246 ms | 78.9% |
| | | Transform | 2.8s | ~14 ms | 4.5% |
| | | DB insert | 10.4s | ~52 ms | 16.6% |
| | | **Total** | **62.4s** | **~312 ms** | 3.21 blocks/s, 771 tx/s |

**Takeaway:** ingestion is latency-bound on RPC round trips. Optimising DB writes could save at most about 7%;
overlapping RPC fetches is where the speedup is.

**Session result:** RPC time per block fell about 18% (300 → 246 ms) in the single profile pass, but end-to-end
throughput only rose about 3.5%, which is inside the spread between runs. DB and transform time also doubled
in that pass even though that code didn't change, which points to machine or Docker load rather than the code.
Connection setup was a small part of the per-call cost; most of it is Alchemy's response time, so parallel
fetching remains the only big lever.

## Context

- Ethereum produces 1 block every 12 s (about 0.083 blocks/s), so the baseline ingests about 38× faster than the chain.
- Environment: laptop (WSL2, 8 cores), Postgres 17 in Docker, Alchemy RPC.
