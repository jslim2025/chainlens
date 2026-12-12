-- When each block was written by the pipeline (not when the chain produced it).
-- The DEFAULT fills it on insert, so the loader code doesn't change.
-- Rows that existed before this migration all get the time the migration ran.
ALTER TABLE blocks
    ADD COLUMN ingested_at TIMESTAMPTZ NOT NULL DEFAULT now();

-- The dashboard joins transactions to blocks; without this every refresh scans all transactions.
CREATE INDEX transactions_block_hash_idx ON transactions (block_hash);

-- Rollback:
--   DROP INDEX transactions_block_hash_idx;
--   ALTER TABLE blocks DROP COLUMN ingested_at;
