from include.extractManager.base_extracter import BaseExtracter
#from logging import Logger
import gzip
import pandas as pd
import urllib
import shutil


class HttpExtract(BaseExtracter):
    """ 
    Extract method for downloading a file using a URL
    """
    def __init__(self, logger=None):
        """
        Initializes an HttpExtract instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def extract(self, src, dst, data_name):
        """
        Performs extraction of resource using URL

        Args
        ---
        src: str
            The source location to the dataset
        dst: Path
            The destination as to where the extracted file(s) will be stored
        data_name: str
            A label identifying the step being carried out. Used for logging
        """
        
        self._logger.info(f"Starting extraction of {data_name}.")
        try:
            with urllib.request.urlopen(src) as response, open(dst, 'wb') as f:
                shutil.copyfileobj(response, f)
        except Exception as e:
            self._logger.error(f"Error trying to extract data source for {data_name}: {e}")
            self._logger.error("EXTRACT UNSUCCESSFUL")
            return
        
        self._logger.info("EXTRACT SUCCESSFUL")