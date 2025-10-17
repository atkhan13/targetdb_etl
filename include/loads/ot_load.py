from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import os

class OtLoad(BaseLoader):
    """
    Load method for Open Targets resource
    """
    def __init__(self, logger=None):
        """
        Initializes an OtLoad instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def load(self, dst, pg_hook, schema, data_name, table_name, header=0):
        """
        Performs loading of Open Targets Data to PostgreSQL database

        Open Targets data is normally multiple files, so is likely to be saved to a directory. This function
        iterates through all files in the directory, reads the parquet file and loads it so the SQL database

        Args
        -----
        dst: str
            The destination as to where the extracted files are stored. Must be a directory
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

        self._logger.info("Iterating through files and loading data")
        directory = os.fsencode(dst)

        i = 0
        for file in os.listdir(directory):
            filename = os.fsdecode(file)
            file_path = str(dst) + '/' + filename
            try:
                df = pd.read_parquet(file_path, engine='fastparquet')
                df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), schema=schema, if_exists='append', index=True, chunksize=1000)
                self._logger.info(f"Successfully loaded {filename}")
            except Exception as e:
                self._logger.error(f"File {filename} not valid, skipping to next")

        self._logger.info("LOAD SUCCESSFUL")