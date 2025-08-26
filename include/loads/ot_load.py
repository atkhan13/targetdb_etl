from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import os

class OtLoad(BaseLoader):
    def __init__(self, logger=None):
        super().__init__(logger)
    def load(self, dst, pg_hook, data_name, table_name, header=0):
        self._logger.info(f"Starting load of {data_name} to {table_name} table")

        self._logger.info("Iterating through files and loading data")
        directory = os.fsencode(dst)

        i = 0
        for file in os.listdir(directory):
            filename = os.fsdecode(file)
            file_path = str(dst) + '/' + filename
            try:
                df = pd.read_parquet(file_path, engine='fastparquet')
                df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), if_exists='append', index=True, chunksize=1000)
                self._logger.info(f"Successfully loaded {filename}")
            except Exception as e:
                self._logger.error(f"File {filename} not valid, skipping to next")

        self._logger.info("LOAD SUCCESSFUL")