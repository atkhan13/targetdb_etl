import logging
#from include.utils.downloadSource import HttpDownloader


class BaseExtracter:
    """
    Abstract base class for all extract plugins in the ETL pipeline.

    This class defines the required interface for extract plugins. 
    Each plugin must implement the `extract` method to handle the 
    retrieval of data from a specific source.
    """
    def __init__(self, logger=None):
        """
        Initialize a BaseExtracter instance.

        Args
        -----
        logger: Optional logger instance; if not provided, a default logger is created.
        """
        if logger is None:
            logger = logging.getLogger(__name__)
            logger.setLevel(logging.INFO)
        self._logger = logger
    def extract(self):
        """
        Abstract method for data extraction.

        This method must be implemented by all subclasses. It should 
        contain the logic for retrieving data from the source and 
        saving it to the staging area or returning it as an object.

        Raises
        -----
        NotImplementedError: If the subclass does not override this method.
        """
        raise NotImplementedError("Extract method must be implemented by extract plugin")