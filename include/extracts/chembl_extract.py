from include.extractManager.base_extracter import BaseExtracter
#from logging import Logger
import gzip
import pandas as pd
import urllib
import shutil
from sh import gunzip
from include.extracts.http_extract import HttpExtract
from pathlib import Path

class ChemblExtract(BaseExtracter):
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
    def extract(self, src, dst, data_name, folder_dst):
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
        folder_dst: str
            String defining the destination for the tar gzipped folder that needs to be unzipped to access the destination file
        """
        
        self._logger.info(f"Starting extraction of {data_name}.")
        self._logger.info("Downloading tar first")
        zip_dst = Path(str(folder_dst) + '.tar.gz')
        downloader = HttpExtract()
        downloader.extract(src, zip_dst, data_name)
        self._logger.info("Gunzipping file")
        gunzip(zip_dst)
        tar_dst = Path(str(folder_dst) + '.tar')
        self._logger.info("Unzipping tar file")
        shutil.unpack_archive(tar_dst, folder_dst)
        self._logger.info("EXTRACT SUCCESSFUL")