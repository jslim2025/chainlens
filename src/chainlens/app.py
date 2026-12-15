from chainlens.ethereum.client import EthereumClient
from chainlens.extract.extract import Extractor
from chainlens.db.postgresLoader import postgresLoader
from chainlens.db.postgresRepo import postgresRepo
import time
from concurrent.futures import ThreadPoolExecutor

PIPELINE_NAME = "eth_blocks"
BLOCKS_TO_BACK_FILL = 100
POLL_SECONDS = 30
MAX_WORKERS = 8
CHUNK_SIZE = 50


def get_finalized_number(extractor) -> int:
    finalized_block = extractor.extract_finalized_block()
    if finalized_block is None:
        raise RuntimeError("RPC returned no data for latest finalized block")
    return int(finalized_block["number"], 16)


# Strictly ascending, and any exception stops the run, so the checkpoint
# only ever covers a contiguous range with no gaps.
def ingest_range(extractor, loader, start, end) -> None:
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        for chunk_start in range(start, end + 1, CHUNK_SIZE):
            block_numbers = range(chunk_start, min(chunk_start + CHUNK_SIZE, end + 1))
            results = executor.map(extractor.extract_block, block_numbers)
            for i, block in zip(block_numbers, results):
                
                if block is None:
                    raise RuntimeError(f"RPC returned no data for block {i}")

                transactions = extractor.extract_transactions(block_dict=block)

                loader.atomic_insert_block(
                    block_info=block, trans_df=transactions, pipeline_name=PIPELINE_NAME
                )

                print("block", i, " loaded.")


def main() -> None:
    client: EthereumClient = EthereumClient()
    extractor: Extractor = Extractor(client)
    loader: postgresLoader = postgresLoader()
    reader: postgresRepo = postgresRepo()
    try:
        while True:
            latest_finalized_block_num: int = get_finalized_number(extractor=extractor)
            checkpoint = reader.get_checkpoint(PIPELINE_NAME)
            start_block_num = (
                checkpoint + 1
                if checkpoint is not None
                else latest_finalized_block_num - BLOCKS_TO_BACK_FILL
            )
            if start_block_num > latest_finalized_block_num:
                print("waiting... already up to date")

            else:
                print(f"checkpoint: {checkpoint}, starting at block {start_block_num}")
                # backfill
                ingest_range(
                    extractor=extractor,
                    loader=loader,
                    start=start_block_num,
                    end=latest_finalized_block_num,
                )
                print(
                    f"latest block ingested : {reader.get_latest_block_num_ingested()}"
                )
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        print("stopping")
    finally:
        reader.close()
        loader.close()


if __name__ == "__main__":
    main()


## TODO transfrom with dbt to get relevant tables
