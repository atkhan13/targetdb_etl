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
    """
    Extract method for Chemical Probes resource.

    This class defines the extraction process for Chemical Probes data.
    This requires an authentification key provided by Chemical Probes 
    which is defined in the .env file.
    """
    def __init__(self, logger=None):
        """
        Initializes an AlphaFoldExtract instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def extract(self, src, dst, data_name):
        """
        Performs extraction of Chemical Probes data.

        Extraction uses API token for Chemical Probes to download resource from URL

        Args
        ---
        src: str
            The source location to the dataset
        dst: Path
            The destination as to where the extracted file(s) will be stored
        data_name: str
            A label identifying the step being carried out. Used for logging

        Notes
        -----
        - Chemical Probes does not usually provide programmatic access to their data
        - Developers running this ETL pipeline for themselves may need to manually download this data
        if they do not have a token.
        """
        self._logger.info(f"Starting extraction of {data_name}.")
        load_dotenv()
        try:
            #Build request with headers
            request = urllib.request.Request(
                src,
                headers={"auth": os.getenv('CHEMICAL_PROBES_AUTH_KEY')}  # Replace with your actual token
            )
            with urllib.request.urlopen(request) as response, open(dst, 'wb') as f:
                shutil.copyfileobj(response, f)
        except Exception as e:
            self._logger.error(f"Error trying to extract data source for {data_name}: {e}")
            self._logger.error("EXTRACT UNSUCCESSFUL")
            return
        
        self._logger.info("EXTRACT SUCCESSFUL")