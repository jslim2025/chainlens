"""ChainLens dashboard (read-only).

Run locally:  uv run streamlit run src/chainlens/dashboard.py
Run in Docker: docker compose up -d --build   ->  http://localhost:8501
"""

import os
from datetime import datetime, timezone

import pandas as pd
import psycopg
import streamlit as st
from dotenv import load_dotenv

from chainlens.app import PIPELINE_NAME, get_finalized_number
from chainlens.ethereum.client import EthereumClient
from chainlens.extract.extract import Extractor

REFRESH_SECONDS = 30
RECENT_BLOCKS = 200
RATE_WINDOW_MINUTES = 60


# ---------- connections (created once, reused across refreshes) ----------

@st.cache_resource
def get_connection() -> psycopg.Connection:
    load_dotenv()
    # autocommit: each SELECT is its own transaction, so this connection never sits
    # "idle in transaction" holding locks (which would block migrations).
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST"),
        port=os.getenv("POSTGRES_PORT"),
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=os.environ["POSTGRES_DB"],
        autocommit=True,
    )


@st.cache_resource
def get_extractor() -> Extractor:
    load_dotenv()
    return Extractor(EthereumClient())


def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    conn = get_connection()
    if conn.closed:  # e.g. Postgres restarted: drop the cached connection and reconnect
        get_connection.clear()
        conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [c.name for c in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)


# ---------- queries ----------

def load_totals() -> dict:
    df = query(
        """
        SELECT
            (SELECT COUNT(*) FROM blocks)       AS blocks,
            (SELECT COUNT(*) FROM transactions) AS transactions,
            (SELECT last_block_number FROM ingestion_checkpoint WHERE pipeline_name = %s) AS checkpoint
        """,
        (PIPELINE_NAME,),
    )
    return df.iloc[0].to_dict()


def load_ingestion_rate() -> pd.DataFrame:
    # generate_series makes one row per minute, so minutes with no blocks show as 0
    # instead of disappearing from the chart.
    return query(
        """
        SELECT m.minute, COUNT(b.block_hash) AS blocks
        FROM generate_series(
                 date_trunc('minute', now()) - make_interval(mins => %s - 1),
                 date_trunc('minute', now()),
                 interval '1 minute'
             ) AS m(minute)
        LEFT JOIN blocks b
               ON b.ingested_at >= m.minute
              AND b.ingested_at <  m.minute + interval '1 minute'
        GROUP BY m.minute
        ORDER BY m.minute
        """,
        (RATE_WINDOW_MINUTES,),
    )


def load_recent_blocks() -> pd.DataFrame:
    # Median, not average: a few transactions with huge fees would skew an average.
    # gas_price is stored in wei; 1 gwei = 1e9 wei.
    return query(
        """
        WITH recent AS (
            SELECT block_hash, block_number
            FROM blocks
            ORDER BY block_number DESC
            LIMIT %s
        )
        SELECT
            r.block_number,
            COUNT(t.hash) AS tx_count,
            percentile_cont(0.5) WITHIN GROUP (ORDER BY t.gas_price::float8) / 1e9 AS median_gas_gwei
        FROM recent r
        LEFT JOIN transactions t ON t.block_hash = r.block_hash
        GROUP BY r.block_number
        ORDER BY r.block_number
        """,
        (RECENT_BLOCKS,),
    )


def load_finalized() -> int | None:
    # Asked from the RPC, not the DB: if the pipeline dies, lag keeps growing here.
    try:
        return get_finalized_number(get_extractor())
    except Exception:
        return None


# ---------- page ----------

st.set_page_config(page_title="ChainLens", layout="wide")
st.title("ChainLens")
st.caption("Ethereum mainnet ingestion: finalized blocks into Postgres")


@st.fragment(run_every=REFRESH_SECONDS)
def render() -> None:
    totals = load_totals()
    finalized = load_finalized()
    checkpoint = totals["checkpoint"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Blocks ingested", f"{totals['blocks']:,}")
    c2.metric("Transactions", f"{totals['transactions']:,}")
    c3.metric("Checkpoint", f"{checkpoint:,}" if checkpoint is not None else "none")
    if finalized is None or checkpoint is None:
        c4.metric("Lag behind finalized", "n/a", help="RPC unavailable or nothing ingested yet")
    else:
        c4.metric(
            "Lag behind finalized",
            f"{finalized - checkpoint:,} blocks",
            help=f"Finalized height {finalized:,} minus checkpoint",
        )

    st.subheader("Ingestion rate")
    st.caption(
        f"Blocks written per minute, last {RATE_WINDOW_MINUTES} min. "
        "Spiky by design: finalized advances about 32 blocks every 6.4 min."
    )
    st.bar_chart(load_ingestion_rate(), x="minute", y="blocks")

    recent = load_recent_blocks()
    left, right = st.columns(2)
    with left:
        st.subheader("Transactions per block")
        st.caption(f"Last {RECENT_BLOCKS} ingested blocks")
        st.bar_chart(recent, x="block_number", y="tx_count")
    with right:
        st.subheader("Median gas price (gwei)")
        st.caption(f"Per block, last {RECENT_BLOCKS} ingested blocks")
        st.line_chart(recent, x="block_number", y="median_gas_gwei")

    st.caption(
        f"Updated {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC, "
        f"refreshes every {REFRESH_SECONDS}s"
    )


render()
