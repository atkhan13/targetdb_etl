from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import gc 
import numpy as np

class BindingdbLoad(BaseLoader):
    """
    Load method for BindingDB data
    """
    def __init__(self, logger=None):
        """
        Initializes a BindingdbLoad instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def load(self, dst, pg_hook, schema, data_name, table_name, header=0):
        """
        Performs loading of bindingDB data onto PosgreSQL database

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
        cols = ["Ki (nM)", "IC50 (nM)", "Kd (nM)", "EC50 (nM)", "kon (M-1-s-1)", "koff (s-1)"]
        bio_cols = ["Ki (nM)", "IC50 (nM)", "Kd (nM)", "EC50 (nM)"]
        for chunk in pd.read_csv(dst, sep='\t', header=header, chunksize=10000):
            self._logger.info(f"Chunk {i} read in")
            chunk = chunk.astype(str)
            to_keep = chunk[chunk["Target Source Organism According to Curator or DataSource"] == "Homo sapiens"]
            for col in cols:
                to_keep[col] = pd.to_numeric(to_keep[col], errors='coerce') 
                if col in bio_cols:
                    p_col = f'p{col}'
                    to_keep[p_col] = to_keep[col].apply(
                        lambda x: -np.log10(x * 1e-9) if pd.notnull(x) and x > 0 else np.nan
                    )
            # Keep rows where any pActivity is > 5
            p_cols = [f'p{c}' for c in bio_cols]
            to_keep = to_keep[to_keep[p_cols].gt(6.5).any(axis=1)]
            to_keep.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), schema=schema, if_exists='append', index=False, chunksize=10000)
            self._logger.info(f"Loaded chunk {i}")
            i+=1
            del chunk
            gc.collect()

        self._logger.info("LOAD SUCCESSFUL")