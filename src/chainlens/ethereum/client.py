from dotenv import load_dotenv
import requests
from typing import Any
import os
import time

MAX_ATTEMPTS: int = 5
BASE_DELAY: int = 1


class EthereumClient:
    def __init__(self):
        load_dotenv()
        self.api_endpoint: str = os.getenv("ALCHEMY_ENDPOINT_URL")
        if self.api_endpoint is None:
            raise ValueError("ALCHEMY_ENDPOINT_URL is not set")
        self.session = requests.Session()

    def rpc_call(self, method: str, params: list[Any]) -> Any:

        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
            "id": 1,
        }
        for i in range(MAX_ATTEMPTS):
            try:
                response: requests.Response = self.session.post(
                    self.api_endpoint, json=payload, timeout=(5, 30)
                )
                response.raise_for_status()
                body = response.json()
                if "error" in body:
                    raise RuntimeError(
                        f"RPC error on {method}: code={body['error'].get('code')} message={body['error'].get('message')}"
                    )
                else:
                    return body["result"]

            except (requests.Timeout, requests.ConnectionError) as e:
                last_error = e
            except requests.HTTPError as e:
                status_code: int = e.response.status_code
                last_error = e
                if status_code != 429 and status_code < 500:
                    raise

            if i >= MAX_ATTEMPTS - 1:
                raise last_error
            wait = BASE_DELAY * 2**i
            print(
                f"retry {i + 1}/{MAX_ATTEMPTS - 1} {method} in {wait}s: {last_error!r}"
            )
            time.sleep(wait)

    def close(self):
        self.session.close()
