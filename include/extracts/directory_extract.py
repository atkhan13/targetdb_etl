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
    def __init__(self, logger=None):
        super().__init__(logger)
    def extract(self, src, dst, data_name):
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