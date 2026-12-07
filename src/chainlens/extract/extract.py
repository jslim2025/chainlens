from chainlens.ethereum.client import EthereumClient
from typing import Any,ClassVar
import pandas as pd

class Extractor :

    COLS_TO_KEEP: ClassVar[tuple[str,...]]=(
        "hash",
        "blockHash",
        "blockNumber",
        "blockTimestamp",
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
        )

    HEX_NUMERIC_COLS : ClassVar[tuple["str"]] = (
        "blockNumber",
        "transactionIndex",
        "value",
        "gas",
        "gasPrice",
        "maxFeePerGas",
        "maxPriorityFeePerGas",
        "nonce",
        "type",
        "chainId",  
    )
    def __init__(self, Eth_client : EthereumClient):
        self.client :EthereumClient = Eth_client

    def extract_block(self,block_num : int ) -> dict[str, Any] | None:

        block_identifier : str  = hex(block_num)

        return self.client.rpc_call("eth_getBlockByNumber", [block_identifier , True])

    def extract_finalized_block(self):
                return self.client.rpc_call("eth_getBlockByNumber", ["finalized" , False])
    # returns alre transfrom columns ready to ingest into db
    def extract_transactions(self,*, block_num :int | None = None, block_dict:dict[str,Any] | None  = None) ->pd.DataFrame:

        if (block_num is None) == (block_dict is None):
             raise ValueError("Provide exactly one of block_num or block_dict")

        elif block_num is not None:

            result : dict[str,Any] | None = self.extract_block(block_num)

            if result is None:

                return pd.DataFrame(columns=self.COLS_TO_KEEP)

            df : pd.DataFrame = pd.DataFrame(result["transactions"])

        elif block_dict is not None:
             df: pd.DataFrame = pd.DataFrame(block_dict["transactions"])
        
        df = df.reindex(columns=self.COLS_TO_KEEP)

        for col in self.HEX_NUMERIC_COLS:
             df[col] = self.hex_to_int_converter(df[col])
        

        return df

    def hex_to_int_converter(self, series :pd.Series ) -> pd.Series:
         
         return pd.Series(
             [
                  int(value,16)
                  if isinstance(value,str)
                  else value if pd.notna(value)else pd.NA
                  for value in series
             ],
             index = series.index,
             name = series.name,
             dtype = object,
         )
    #todo test 100 blocks load into db and test idempotetncy 
          
