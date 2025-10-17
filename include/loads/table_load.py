from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import gc 

class TableLoad(BaseLoader):
    """
    Load method for resources represented as a table
    """
    def __init__(self, logger=None):
        """
        Initializes a TableLoad instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def load(self, dst, pg_hook, schema, data_name, table_name, header=0):
        """
        Performs loading of resources represented as a table to PostreSQL database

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
        header: int
            Typically 0 or None depending on if column names are inferred from first line of file or do not exist
        """

        self._logger.info(f"Starting load of {data_name} to {table_name} table")
        
        self._logger.info("Reading data in chunks and loading it into table")
        i = 1
        for chunk in pd.read_csv(dst, sep='\t', header=header, chunksize=10000):
            self._logger.info(f"Chunk {i} read in")
            chunk = chunk.astype(str)
            chunk.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), schema=schema, if_exists='append', index=False, chunksize=10000)
            self._logger.info(f"Loaded chunk {i}")
            i+=1
            del chunk
            gc.collect()

        self._logger.info("LOAD SUCCESSFUL")