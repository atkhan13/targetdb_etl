from include.extractManager.base_extracter import BaseExtracter
#from logging import Logger
import gzip
import pandas as pd
import urllib
import shutil
from include.extracts.http_extract import HttpExtract
from pathlib import Path

class TarExtract(BaseExtracter):
    """ 
    Extract method for downloading a file using a URL and extracting tar contents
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
        self._logger.info("Downloading tar first")
        tar_dst = Path(str(dst) + '.tar')
        downloader = HttpExtract()
        downloader.extract(src, tar_dst, data_name)
        self._logger.info("Unzipping tar file")
        shutil.unpack_archive(tar_dst, dst)
        self._logger.info("EXTRACT SUCCESSFUL")