"""Ingestion benchmark.

Runs the real ingestion code over a FIXED historical block range against a
SEPARATE database (<POSTGRES_DB>_bench), so it never touches live data or the
real checkpoint. Tables are truncated before every run so ON CONFLICT DO NOTHING
can't skip work and make a run look faster than it is.

Usage:
    uv run python -m chainlens.bench                  # end-to-end, 3 runs
    uv run python -m chainlens.bench --profile        # where does the time go? (RPC vs DB)
    uv run python -m chainlens.bench --start 25900000 --count 300 --runs 5

Keep --start/--count identical between baseline and "after" runs.
"""

import argparse
import contextlib
import io
import os
import statistics
import subprocess
import time
from datetime import date
from pathlib import Path

import psycopg
from dotenv import load_dotenv

DEFAULT_START = 25_900_000  # fixed historical block; do not change between comparisons
DEFAULT_COUNT = 200
MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "db" / "migrations"


# ---------- bench database setup ----------

def _conn_kwargs(dbname: str) -> dict:
    return dict(
        host=os.getenv("POSTGRES_HOST"),
        port=os.getenv("POSTGRES_PORT"),
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=dbname,
        autocommit=True,
    )


def setup_bench_db() -> str:
    """Create <POSTGRES_DB>_bench with the project migrations if it doesn't exist,
    and point POSTGRES_DB at it so postgresLoader connects there."""
    load_dotenv()
    bench_db = f"{os.environ['POSTGRES_DB']}_bench"

    with psycopg.connect(**_conn_kwargs("postgres")) as admin:
        exists = admin.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (bench_db,)
        ).fetchone()
        if not exists:
            admin.execute(f'CREATE DATABASE "{bench_db}"')
            with psycopg.connect(**_conn_kwargs(bench_db)) as conn:
                for sql_file in sorted(MIGRATIONS_DIR.glob("*.sql")):
                    conn.execute(sql_file.read_text())
            print(f"created {bench_db} and applied migrations")

    # load_dotenv() won't override an existing env var, so the loader picks this up.
    os.environ["POSTGRES_DB"] = bench_db
    return bench_db


def reset_tables(bench_db: str) -> None:
    with psycopg.connect(**_conn_kwargs(bench_db)) as conn:
        conn.execute("TRUNCATE transactions, blocks, ingestion_checkpoint")


def count_rows(bench_db: str) -> tuple[int, int]:
    with psycopg.connect(**_conn_kwargs(bench_db)) as conn:
        blocks = conn.execute("SELECT COUNT(*) FROM blocks").fetchone()[0]
        txs = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    return blocks, txs


# ---------- benchmark modes ----------

def run_end_to_end(start: int, end: int) -> float:
    """Times the REAL ingest_range from app.py, so any optimisation you make there
    shows up here. Returns elapsed seconds."""
    from chainlens.app import ingest_range
    from chainlens.db.postgresLoader import postgresLoader
    from chainlens.ethereum.client import EthereumClient
    from chainlens.extract.extract import Extractor

    extractor = Extractor(EthereumClient())
    loader = postgresLoader()
    try:
        t0 = time.perf_counter()
        with contextlib.redirect_stdout(io.StringIO()):  # silence per-block prints
            ingest_range(extractor=extractor, loader=loader, start=start, end=end)
        return time.perf_counter() - t0
    finally:
        loader.close()


def run_profile(start: int, end: int) -> tuple[float, float, float]:
    """Sequential diagnostic loop that times each phase separately.
    Mirrors the steps in ingest_range; use it to decide WHAT to optimise.
    Returns (rpc_seconds, transform_seconds, db_seconds)."""
    from chainlens.app import PIPELINE_NAME
    from chainlens.db.postgresLoader import postgresLoader
    from chainlens.ethereum.client import EthereumClient
    from chainlens.extract.extract import Extractor

    extractor = Extractor(EthereumClient())
    loader = postgresLoader()
    rpc = transform = db = 0.0
    try:
        for i in range(start, end + 1):
            t0 = time.perf_counter()
            block = extractor.extract_block(i)
            t1 = time.perf_counter()
            txs = extractor.extract_transactions(block_dict=block)
            t2 = time.perf_counter()
            loader.atomic_insert_block(
                block_info=block, trans_df=txs, pipeline_name=PIPELINE_NAME
            )
            t3 = time.perf_counter()
            rpc += t1 - t0
            transform += t2 - t1
            db += t3 - t2
    finally:
        loader.close()
    return rpc, transform, db


# ---------- reporting ----------

def git_rev() -> str:
    try:
        rev = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True
        ).strip()
        dirty = subprocess.run(["git", "diff", "HEAD", "--quiet"]).returncode != 0
        return rev + ("-dirty" if dirty else "")
    except Exception:
        return "unknown"


def main() -> None:
    p = argparse.ArgumentParser(description="ChainLens ingestion benchmark")
    p.add_argument("--start", type=int, default=DEFAULT_START)
    p.add_argument("--count", type=int, default=DEFAULT_COUNT)
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--profile", action="store_true", help="split time into RPC / transform / DB")
    args = p.parse_args()

    start, end = args.start, args.start + args.count - 1
    bench_db = setup_bench_db()
    print(f"bench db: {bench_db} | blocks {start}..{end} ({args.count}) | commit {git_rev()}")

    if args.profile:
        reset_tables(bench_db)
        rpc, transform, db = run_profile(start, end)
        total = rpc + transform + db
        _, txs = count_rows(bench_db)
        print(f"\ntotal {total:.1f}s | {args.count / total:.2f} blocks/s | {txs / total:.0f} tx/s")
        for name, secs in (("RPC fetch", rpc), ("transform", transform), ("DB insert", db)):
            print(f"  {name:<10} {secs:7.1f}s  {100 * secs / total:5.1f}%")
        return

    elapsed: list[float] = []
    txs = 0
    for run in range(1, args.runs + 1):
        reset_tables(bench_db)
        secs = run_end_to_end(start, end)
        blocks, txs = count_rows(bench_db)
        if blocks != args.count:
            raise RuntimeError(f"expected {args.count} blocks, found {blocks}; result is invalid")
        elapsed.append(secs)
        print(f"run {run}: {secs:.1f}s  {args.count / secs:.2f} blocks/s  {txs / secs:.0f} tx/s")

    med = statistics.median(elapsed)
    print(f"\nmedian: {med:.1f}s  {args.count / med:.2f} blocks/s  {txs / med:.0f} tx/s")
    print("\nrow for docs/metrics.md:")
    print(
        f"| {date.today()} | {git_rev()} | {start}..{end} | {args.runs} "
        f"| {args.count / med:.2f} | {txs / med:.0f} | <what changed> |"
    )


if __name__ == "__main__":
    main()
