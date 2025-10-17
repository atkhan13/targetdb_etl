from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import sqlite3

class CompoundLoad(BaseLoader):
    """
    Load method for ChEMBL Compounds

    """
    def __init__(self, logger=None):
        """
        Initializes an CompoundLoad instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def load(self, dst, pg_hook, schema, data_name, table_name, header=0):
        """
        Performs loading of ChEMBL Compound data to PostgreSQL database

        ChEMBL resource is a SQLite database. This method creates a query to join 
        relevant tables together related to properties of all compounds within the
        database and loads this information onto Postgres

        Args
        -----
        dst: str
            The destination as to where the extracted files are stored.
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
        
        self._logger.info("Reading data in")
        con = sqlite3.connect(dst)
        cursor = con.cursor()
        
        query = """SELECT cp.*, md.max_phase, md.black_box_warning, md.withdrawn_flag
            FROM compound_properties AS cp
            INNER JOIN molecule_dictionary AS md
                ON cp.molregno = md.molregno;"""
        

        self._logger.info('Loading data into table')
        df = pd.read_sql_query(query, con)
        df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), schema=schema, if_exists='replace', index=False, chunksize=1000)
        con.close()
        self._logger.info('LOAD SUCCESSFUL')
