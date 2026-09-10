CREATE TABLE blocks (
    block_hash TEXT  PRIMARY KEY,
    block_number BIGINT NOT NULL UNIQUE,
    block_timestamp TIMESTAMPTZ ,
    parent_hash TEXT NOT NULL

)
;

CREATE TABLE transactions (

    hash TEXT PRIMARY KEY,
    block_hash TEXT,
    transaction_index INTEGER,
    from_address TEXT,
    to_address TEXT,
    value NUMERIC(78,0),
    gas BIGINT ,
    gas_price NUMERIC(78,0),
    max_fee_per_gas NUMERIC(78,0),
    max_priority_fee_per_gas NUMERIC(78,0),
    nonce BIGINT,
    type SMALLINT,
    chain_id BIGINT,
    input TEXT NOT NULL,

    FOREIGN KEY(block_hash)
        REFERENCES blocks(block_hash)


)