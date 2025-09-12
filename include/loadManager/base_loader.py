import logging
#from include.utils.downloadSource import HttpDownloader
#from include.utils.downloadSource.HttpDownloader import download
from airflow.hooks.postgres_hook import PostgresHook
import os
from pathlib import Path

class BaseLoader:
    """
    Abstract base class for all load plugins in the ETL pipeline

    This class defines the required interface for load plugins.
    Each plugin must implement the 'load' method to handle the 
    loading of raw data in the staging directory to the PostgreSQL
    database
    """
    def __init__(self, logger=None):
        """
        Initialize a BaseLoader instance.

        Args
        -----
        logger: Optional logger instance; if not provided, a default logger is created.
        """
        if logger is None:
            logger = logging.getLogger(__name__)
            logger.setLevel(logging.INFO)
        self._logger = logger
    def validate(self, dst):
        """
        Method to validate destination file/folder created from the extract tast exists

        This method is called before calling the load function to ensure that the resource 
        that needs to be loaded exists. 

        Args
        -----
        dst: Path 
            The destination as to where the extracted file(s) is/are stored
        
        Returns
        -----
        bool: True if resource is found in staging directory, False if not
        """
        exists = os.path.isfile(Path(dst)) or os.path.isdir(Path(dst))
        if exists:
            self._logger.info("Extraction validated and source exists in staging directory, proceeding with load")
            return exists
        else:
            self._logger.error("Cannot find source in staging directory, skipping load")
            return exists
    def load(self):

        """
        Abstract method for data loading.

        This method must be implemented by all subclasses. It should 
        contain the logic for loading data from the raw resource saved 
        in the staging directory to the PostgreSQL database

        Raises
        -----
        NotImplementedError: If the subclass does not override this method.
        """
        raise NotImplementedError("Load method must be implemented by load plugin")