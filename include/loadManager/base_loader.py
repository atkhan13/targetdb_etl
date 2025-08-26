import logging
#from include.utils.downloadSource import HttpDownloader
#from include.utils.downloadSource.HttpDownloader import download
from airflow.hooks.postgres_hook import PostgresHook
import os
from pathlib import Path

class BaseLoader:
    def __init__(self, logger=None):
        if logger is None:
            logger = logging.getLogger(__name__)
            logger.setLevel(logging.INFO)
        self._logger = logger
    def validate(self, dst):
        exists = os.path.isfile(Path(dst)) or os.path.isdir(Path(dst))
        if exists:
            self._logger.info("Extraction validated and source exists in staging directory, proceeding with load")
            return exists
        else:
            self._logger.error("Cannot find source in staging directory, skipping load")
            return exists
    def load(self):
        raise NotImplementedError("Load method must be implemented by load plugin")