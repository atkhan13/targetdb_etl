from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import os
import re
import csv
import rdflib
from pathlib import Path
#from rdfpandas.graph import to_dataframe

class TtlLoad(BaseLoader):
    def __init__(self, logger=None):
        super().__init__(logger)
    def load(self, dst, pg_hook, data_name, table_name, header=0):
        self._logger.info(f"Starting load of {data_name} to {table_name} table")

        files = os.listdir(dst)
        for file in files:
            filepath = Path.joinpath(dst, file)
            g = rdflib.Graph()
            result = g.parse(filepath, format='ttl')
            df = to_dataframe(g)
            print(df)
            break
        # with open(dst, 'r') as file:
        #     print(file)
        #     lines = file.readlines()
        #     print(lines)
        #     i = 10
        #     for line in lines:
        #         print(line)
        #         if i == 10:
        #             break
        #         i +=1

        # parquet_file = pq.ParquetFile(dst)

        # for batch in parquet_file.iter_batches():
        #     print("RecordBatch")
        #     batch_df = batch.to_pandas()
        #     batch_df = batch_df[['id', 'patent_number', 'country', 'publication_date', 'asignee', 'title']]
        #     print(batch_df)
        #     break
        #     batch_df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), if_exists='append', index=False)
        #     break
        #df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), if_exists='replace', index=True, chunksize=1000)
        #self._logger.info(f"Successfully loaded {filename}")

        self._logger.info("LOAD SUCCESSFUL")