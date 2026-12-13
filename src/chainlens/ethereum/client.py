from dotenv import load_dotenv
import requests
from typing import Any, ClassVar
import os


class EthereumClient:
    def __init__(self):
        load_dotenv()
        self.api_endpoint: str = os.getenv("ALCHEMY_ENDPOINT_URL")
        if self.api_endpoint is None:
            raise ValueError("ALCHEMY_ENDPOINT_URL is not set")

    def rpc_call(self, method: str, params: list[Any]) -> Any:

        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
            "id": 1,
        }
        response: requests.Response = requests.post(
            self.api_endpoint, json=payload, timeout=(5, 30)
        )
        response.raise_for_status()
        body = response.json()
        if "error" in body:
            raise RuntimeError(
                f"RPC error on {method}: code={body['error'].get('code')} message={body['error'].get('message')}"
            )

        return body["result"]
