import requests
from dotenv import load_dotenv
import pandas as pd
import os 

load_dotenv()
API_ENDPOINT = os.getenv("ALCHEMY_ENDPOINT_URL")

### payload structure 
payload = {
    "jsonrpc" : "2.0",
    "method":"eth_getBlockByNumber",
    "params":["finalized", True],
    "id": 1
}

cols = [
    ""
]
response = requests.post(API_ENDPOINT,json = payload)
data = response.json()
transactions = data["result"]['transactions']
# print(transactions[0])

df = pd.DataFrame(transactions)
columns_to_keep = [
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
]

df = df[columns_to_keep]
print(df)
block_number = int(data["result"]["number"],16)
print("blocknumber in hex:", hex(block_number))
print("block number :", block_number)

# for tx in transactions:
#     print(tx)