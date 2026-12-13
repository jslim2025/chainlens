import os

import psycopg
from dotenv import load_dotenv


class postgresRepo:
    def __init__(self) -> None:
        load_dotenv()
        self.db_connection = psycopg.connect(
            host=os.getenv("POSTGRES_HOST"),
            port=os.getenv("POSTGRES_PORT"),
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            dbname=os.environ["POSTGRES_DB"],
            autocommit=True,
        )

    def get_latest_block_num_ingested(self) -> int:

        with self.db_connection.cursor() as cur:
            cur.execute(
                """
                    SELECT COALESCE(MAX(block_number),-1)
                    FROM blocks
                """
            )
            result = cur.fetchone()
        return result[0]

    def get_checkpoint(self, pipeline_name: str) -> int | None:
        # None means this pipeline has never committed a block.
        with self.db_connection.cursor() as cur:
            cur.execute(
                """
                    SELECT last_block_number
                    FROM ingestion_checkpoint
                    WHERE pipeline_name = %s
                """,
                (pipeline_name,),
            )
            result = cur.fetchone()
        return result[0] if result is not None else None

    def close(self) -> None:
        self.db_connection.close()
