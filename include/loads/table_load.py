from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import gc 

class TableLoad(BaseLoader):
    def __init__(self, logger=None):
        super().__init__(logger)
    def load(self, dst, pg_hook, data_name, table_name, header=0):
        self._logger.info(f"Starting load of {data_name} to {table_name} table")
        
        self._logger.info("Reading data in chunks and loading it into table")
        i = 1
        for chunk in pd.read_csv(dst, sep='\t', header=header, chunksize=10000):
            self._logger.info(f"Chunk {i} read in")
            chunk = chunk.astype(str)
            chunk.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), if_exists='append', index=False, chunksize=10000)
            self._logger.info(f"Loaded chunk {i}")
            i+=1
            del chunk
            gc.collect()

        self._logger.info("LOAD SUCCESSFUL")