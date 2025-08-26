import logging
from include.utils.downloadSource import HttpDownloader
#from include.utils.downloadSource.HttpDownloader import download
from airflow.hooks.postgres_hook import PostgresHook

class IPluginCore:
    def __init__(self, logger=None):
        if logger is None:
            logger = logging.getLogger(__name__)
            logger.setLevel(logging.INFO)
        self._logger = logger
    def extract(self, extract_type, src, dest):
        # if extract_type == 'http_download':
        #     HttpDownloader().download(src=src, dst=dest)
        # else:
        #     raise NotImplementedError("Extract method must be implemented by plugin")
        raise NotImplementedError("Extract method must be implemented by plugin")
    def transform(self):
        raise NotImplementedError("Transform method must be implemented by plugin")
    def load(self):
        raise NotImplementedError("Load method must be implemented by plugin")