from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import gc 

class ExcelLoad(BaseLoader):
    def __init__(self, logger=None):
        super().__init__(logger)
    def load(self, dst, pg_hook, data_name, table_name, header=0):
        self._logger.info(f"Starting load of {data_name} to {table_name} table")
        
        self._logger.info("Reading data and loading it into table")
        i = 1
        df = pd.read_excel(dst)
        df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), if_exists='replace', index=False, chunksize=10000)

        self._logger.info("LOAD SUCCESSFUL")