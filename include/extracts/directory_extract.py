from include.extractManager.base_extracter import BaseExtracter
#from logging import Logger
import gzip
import pandas as pd
import urllib
import shutil
import requests
from bs4 import BeautifulSoup
from include.utils.util import make_destination_foler
from include.extracts.http_extract import HttpExtract
from pathlib import Path


class DirectoryExtract(BaseExtracter):
    """
    Extract method for resources that require downloading of all files in a directory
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
        Performs extraction of all files in a directory

        Because this plugin extracts multiple files, make_destination_folder is 
        first called to make the directory to save the files to. The extract method
        then looks for all the file urls and patches on the destination path so
        that the http_extract method saves the file into the correct directory
        under the correct filename

        Args
        ---
        src: str
            The source location to the dataset
        dst: Path
            The destination as to where the extracted file(s) will be stored. Must be a directory name
        data_name: str
            A label identifying the step being carried out. Used for loggin
        """

        self._logger.info(f"Starting extraction of {data_name}.")
        self._logger.info("Multiple file extraction requires directory specification.")
        make_destination_foler(dst)
        response = requests.get(src)
        if response.status_code == 200:
            soup = BeautifulSoup(response.content, 'html.parser')
            file_urls = [link['href'] for link in soup.find_all('a')] 
            src_urls = [src + '/' + link for link in file_urls]
            dst_urls = [Path(str(dst) + '/' + url ) for url in file_urls]
            print(dst_urls)
            downloader = HttpExtract()
            for i in range(len(file_urls)):
                downloader.extract(src_urls[i], dst_urls[i], file_urls[i])
        else:
            self._logger.error(f"Error trying to extract data source for {data_name}")
            self._logger.error("EXTRACT UNSUCCESSFUL")
            return
        
        self._logger.info("EXTRACT SUCCESSFUL")