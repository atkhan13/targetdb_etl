from include.extractManager.base_extracter import BaseExtracter
#from logging import Logger
import gzip
import pandas as pd
import urllib
import shutil


class HttpExtract(BaseExtracter):
    def __init__(self, logger=None):
        super().__init__(logger)
    def extract(self, src, dst, data_name):
        self._logger.info(f"Starting extraction of {data_name}.")
        try:
            with urllib.request.urlopen(src) as response, open(dst, 'wb') as f:
                shutil.copyfileobj(response, f)
        except Exception as e:
            self._logger.error(f"Error trying to extract data source for {data_name}: {e}")
            self._logger.error("EXTRACT UNSUCCESSFUL")
            return
        
        self._logger.info("EXTRACT SUCCESSFUL")