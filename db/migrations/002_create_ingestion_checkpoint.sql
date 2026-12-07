-- One row per pipeline. last_block_number is the highest block such that
-- every block from the pipeline's start up to it has been loaded.
CREATE TABLE ingestion_checkpoint (
    pipeline_name TEXT PRIMARY KEY,
    last_block_number BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
