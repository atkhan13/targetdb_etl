from include.extractManager.base_extracter import BaseExtracter
from sh import gunzip
from include.extracts.http_extract import HttpExtract
from pathlib import Path


class GunzipExtract(BaseExtracter):
    def __init__(self, logger=None):
        super().__init__(logger)
    def extract(self, src, dst, data_name):
        self._logger.info(f"Starting extraction of {data_name}.")
        self._logger.info("Downloading gzip first")
        dst = Path(str(dst) + '.gz')
        downloader = HttpExtract()
        downloader.extract(src, dst, data_name)
        self._logger.info("Unzipping file")
        gunzip(dst)
        self._logger.info("EXTRACT SUCCESSFUL")