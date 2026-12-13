import os 

import psycopg
from dotenv import load_dotenv
from typing import Any,ClassVar
from datetime import datetime, timezone
import pandas as pd

class postgresLoader:
    def __init__(self) -> None:
        load_dotenv()
        self.db_connection = psycopg.connect(
            host = os.getenv("POSTGRES_HOST"),
            port = os.getenv("POSTGRES_PORT"),
            user = os.environ["POSTGRES_USER"],
            password = os.environ["POSTGRES_PASSWORD"],
            dbname = os.environ["POSTGRES_DB"],
            autocommit=True,
        )

    def _insert_block(self,block_info : dict[str, Any]) :
        row = self._block_to_row(block_info)

       
        
        with self.db_connection.cursor() as cur :
            cur.execute(
                """
                INSERT INTO BLOCKS(
                    block_hash, block_number ,block_timestamp, parent_hash 
                )
                VALUES(%s,%s,%s,%s)
                ON CONFLICT(block_hash)
                DO NOTHING
                
                """,
                row

            )
           

    def _insert_transactions(self, trans_df : pd.DataFrame) -> bool:
        rows = self._transactions_to_rows(trans_df)

        
        with self.db_connection.cursor() as cur:
            cur.executemany(
                """
                    INSERT INTO TRANSACTIONS(
                        hash,
                        block_hash,
                        transaction_index,
                        from_address,
                        to_address,
                        value,
                        gas,
                        gas_price,
                        max_fee_per_gas,
                        max_priority_fee_per_gas,
                        nonce,type
                        ,chain_id
                        ,input
                    )
                    VALUES(
                    %s,%s,%s,%s,%s,%s,%s,
                    %s,%s,%s,%s,%s,%s,%s
                    )
                    ON CONFLICT(hash)
                    DO NOTHING
                    
                """,
                rows,

            )
    def _advance_checkpoint(self, pipeline_name : str, block_number : int) -> None:
        # The WHERE clause stops a rerun of an older block from moving the checkpoint backwards.
        with self.db_connection.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ingestion_checkpoint(pipeline_name, last_block_number)
                VALUES(%s,%s)
                ON CONFLICT(pipeline_name)
                DO UPDATE SET
                    last_block_number = EXCLUDED.last_block_number,
                    updated_at = now()
                WHERE ingestion_checkpoint.last_block_number < EXCLUDED.last_block_number
                """,
                (pipeline_name, block_number)
            )

    def atomic_insert_block(self, block_info : dict[str, Any], trans_df : pd.DataFrame, pipeline_name : str) -> None:
        # Block, transactions and checkpoint commit together or not at all,
        # so the checkpoint can never point past data that isn't in the DB.
        with self.db_connection.transaction():

            self._insert_block(block_info= block_info)

            self._insert_transactions(trans_df=trans_df)

            self._advance_checkpoint(pipeline_name, int(block_info["number"], 16))




    def close(self)-> None:
        self.db_connection.close()
    @staticmethod
    def _block_to_row(block : dict[str, Any]) -> tuple[str,int, datetime, str]: 
        return (
            block["hash"],
            int(block["number"],16),
            datetime.fromtimestamp(
                int(block["timestamp"], 16),
                tz = timezone.utc
            ),
            block["parentHash"]
        )

    @staticmethod
    def _transactions_to_rows(df: pd.DataFrame) -> list[tuple]:
        cols =[
                "hash",
                "blockHash",
                "transactionIndex",
                "from",
                "to",
                "value",
                "gas",
                "gasPrice",
                "maxFeePerGas",
                "maxPriorityFeePerGas",
                "nonce",
                "type",
                "chainId",
                "input"
        ]
        return[
            tuple(None if pd.isna(value) else value for value in row)
            for row in df[cols].itertuples(index = False, name = None)
        ]
        
    