from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import gc 

class ExcelLoad(BaseLoader):
    """
    Load method for Excel data sources

    """
    def __init__(self, logger=None):
        """
        Initializes an ExcelLoad instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def load(self, dst, pg_hook, schema, data_name, table_name, header=0):
        """
        Performs loading of Excel data to PostgreSQL database

        Args
        -----
        dst: str
            The destination as to where the extracted files are stored
        pg_hook: PostgresHook
            Interacts with Postgres
        schema: str
            Name of schema in Postgres database to load table to
        data_name: str
            A label identifying the step being carried out. Used for logging
        table_name: str
            Name of the table to load data onto in PostgreSQL database
        """
        self._logger.info(f"Starting load of {data_name} to {table_name} table")
        
        self._logger.info("Reading data and loading it into table")
        i = 1
        df = pd.read_excel(dst)
        df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), schema=schema, if_exists='replace', index=False, chunksize=10000)

        self._logger.info("LOAD SUCCESSFUL")