import requests
from dotenv import load_dotenv
import pandas as pd
import os 
from chainlens.ethereum.client import EthereumClient
from chainlens.extract.extract import Extractor
from chainlens.db.postgresLoader import postgresLoader
from chainlens.db.postgresRepo import postgresRepo


client : EthereumClient = EthereumClient()
extractor : Extractor = Extractor(client)
loader : postgresLoader = postgresLoader()
reader : postgresRepo = postgresRepo()

PIPELINE_NAME = "eth_blocks"
block_num : int = 25904199
BLOCKS_TO_BACK_FILL = 100

# Resume right after the checkpoint; on the very first run start the backfill window.
checkpoint = reader.get_checkpoint(PIPELINE_NAME)
start_block = checkpoint + 1 if checkpoint is not None else block_num - BLOCKS_TO_BACK_FILL
print(f"checkpoint: {checkpoint}, starting at block {start_block}")

# Strictly ascending, and any exception stops the run, so the checkpoint
# only ever covers a contiguous range with no gaps.
for i in range(start_block, block_num + 1):

    block = extractor.extract_block(i)
    if block is None:
        raise RuntimeError(f"RPC returned no data for block {i}")

    transactions = extractor.extract_transactions(block_dict = block)

    loader.atomic_insert_block(block_info=block, trans_df= transactions, pipeline_name=PIPELINE_NAME)

    print("block", i ," loaded.")


print(f"latest block ingested : {reader.get_latest_block_num_ingested()}")

## TODO ingest latest finalized block up to 1000 blocks and continously ingest blocks 
## TODO transfrom with dbt to get relevant tables


