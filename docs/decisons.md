## ChainLens Architecture Decisions

### 1. PostgreSQL over DuckDB

**Decision:** Use PostgreSQL as the main database for ChainLens instead of DuckDB.

**Trade-off:** PostgreSQL is better suited for incremental writes, indexing, concurrent access, and API serving, but may be less efficient than DuckDB for very large analytical scans.

---

### 2. ELT Pipeline

**Decision:** Use an ELT pipeline where minimally processed Ethereum data is first loaded into PostgreSQL and transformed later using dbt.

**Trade-off:** This requires additional storage for raw data but preserves source-level information and makes transformations easier to reproduce and change.

---

### 3. Store Relevant Raw Fields Only

**Decision:** Store only Ethereum transaction fields relevant to ChainLens instead of storing the entire RPC response.

**Trade-off:** This reduces storage usage and simplifies the schema, but discarded fields must be fetched again from the RPC provider if they are needed later.

---

### 4. Historical Backfill with Fixed Boundary

**Decision:** Capture a fixed block boundary at the start of the historical backfill and ingest backwards until the initial dataset is collected.

**Trade-off:** The backfill does not include blocks produced while it is running, but it avoids continuously chasing a moving chain tip and makes ingestion deterministic.

---

### 5. Incremental Ingestion with Checkpointing

**Decision:** Store the last successfully processed block and use it as a checkpoint for subsequent incremental ingestion runs.

**Trade-off:** The database may temporarily lag behind Ethereum, but checkpointing prevents missing blocks and allows failed ingestion jobs to resume safely.

---

### 6. Eventual Consistency

**Decision:** Accept eventual consistency between Ethereum and the ChainLens database rather than requiring the database to always match the live chain tip.

**Trade-off:** ChainLens may contain slightly outdated data at any given moment, but the architecture becomes simpler and more reliable.

---

### 7. Idempotent Ingestion

**Decision:** Make ingestion idempotent by using unique identifiers such as transaction hashes to prevent duplicate records when blocks are reprocessed.

**Trade-off:** Duplicate checks and database constraints add some write overhead but make retries and recovery significantly safer.

---

### 8. Ingest Finalized Ethereum Blocks

**Decision:** Ingest finalized Ethereum blocks instead of the latest block to reduce the risk of processing blocks that may later be reorganized.

**Trade-off:** The pipeline sacrifices some real-time freshness in exchange for stronger consistency, fewer reorg-related corrections, and simpler ingestion logic.

---

### 9. Append Historical Data

**Decision:** Treat the initial 10,000 transactions as the starting dataset and continue appending new transactions instead of maintaining a fixed 10,000-row window.

**Trade-off:** Historical analytics remain possible, but PostgreSQL storage usage will increase over time.

---

### 10. Archive Historical Data Only When Needed

**Decision:** Keep historical transactions in PostgreSQL initially and introduce archival to Parquet or DuckDB only when storage or analytical performance becomes a real limitation.

**Trade-off:** The initial architecture remains simple, but PostgreSQL may eventually become less cost-efficient for large historical datasets.


