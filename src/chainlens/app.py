import requests
from dotenv import load_dotenv
import pandas as pd
import os 
from chainlens.ethereum.client import EthereumClient
from chainlens.extract.extract import Extractor


client : EthereumClient = EthereumClient()
extractor : Extractor = Extractor(client)

block_num : int = 25904199
result : pd.DataFrame = extractor.extract_transactions(block_num)
print(result)

print(result.columns    )





