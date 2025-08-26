from include.extractManager.base_extracter import BaseExtracter
#from logging import Logger
import gzip
import pandas as pd
import urllib
import shutil
import os
from dotenv import load_dotenv, find_dotenv
import requests

class ProbesExtract(BaseExtracter):
    def __init__(self, logger=None):
        super().__init__(logger)
    def extract(self, src, dst, data_name):
        self._logger.info(f"Starting extraction of {data_name}.")
        try:
            #Build request with headers
            request = urllib.request.Request(
                src,
                headers={"auth": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJkYXRhIjp7ImtleSI6IjRhMTViNmJjMDYxNDA0MzZiMTgzYzIyN2Q2Njc2NTE1IiwidXNlciI6IjQ4NTUwMiJ9LCJleHAiOjE3Nzk1NDgxMzcxMzksImlhdCI6MTc0ODAxMjEzN30.Hq-Sc7uDVWPxX1glH8v17L54emfcN2yJPK-agH40NpI"}  # Replace with your actual token
            )
            print(request)
            with urllib.request.urlopen(request) as response, open(dst, 'wb') as f:
                shutil.copyfileobj(response, f)
        except Exception as e:
            self._logger.error(f"Error trying to extract data source for {data_name}: {e}")
            self._logger.error("EXTRACT UNSUCCESSFUL")
            return
        
        self._logger.info("EXTRACT SUCCESSFUL")