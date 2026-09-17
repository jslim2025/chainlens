import requests
from dotenv import load_dotenv
import pandas as pd
import os 
from chainlens.ethereum.client import EthereumClient
from chainlens.extract.extract import Extractor
from chainlens.db.postgresLoader import postgresLoader


client : EthereumClient = EthereumClient()
extractor : Extractor = Extractor(client)
loader : postgresLoader = postgresLoader()

block_num : int = 25904199
BLOCKS_TO_BACK_FILL = 100
for i in range(block_num - BLOCKS_TO_BACK_FILL, block_num):

    block = extractor.extract_block(i)

    transactions = extractor.extract_transactions(block_dict = block)

    loader.atomic_insert_block(block_info=block, trans_df= transactions)

    print("block", i ," loaded.")



## TODO add checkpointint , test idempotnentcy 


