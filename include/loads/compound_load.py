from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import sqlite3

class CompoundLoad(BaseLoader):
    def __init__(self, logger=None):
        super().__init__(logger)
    def load(self, dst, pg_hook, data_name, table_name, header=0):
        self._logger.info(f"Starting load of {data_name} to {table_name} table")
        
        self._logger.info("Reading data in")
        con = sqlite3.connect(dst)
        cursor = con.cursor()
        
        query = """SELECT cp.*, md.max_phase, md.black_box_warning, md.withdrawn_flag
            FROM compound_properties AS cp
            INNER JOIN molecule_dictionary AS md
                ON cp.molregno = md.molregno;"""
        

        self._logger.info('Loading data into table')
        df = pd.read_sql_query(query, con)
        df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), if_exists='replace', index=False, chunksize=1000)
        con.close()
        self._logger.info('LOAD SUCCESSFUL')
