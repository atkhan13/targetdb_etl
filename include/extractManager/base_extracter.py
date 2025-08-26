import logging
from include.utils.downloadSource import HttpDownloader


class BaseExtracter:
    def __init__(self, logger=None):
        if logger is None:
            logger = logging.getLogger(__name__)
            logger.setLevel(logging.INFO)
        self._logger = logger
    def extract(self):
        raise NotImplementedError("Extract method must be implemented by extract plugin")