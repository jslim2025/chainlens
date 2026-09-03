from chainlens.ethereum.client import EthereumClient
from typing import Any

class Extractor :
    def __init__(self, Eth_client : EthereumClient):
        self.client = Eth_client

    def extract_block(self,block_num : int ) -> dict[str, Any] | None:

        block_identifier : str  = hex(block_num)

        return self.client.rpc_call("eth_getBlockByNumber", [block_identifier , True])

