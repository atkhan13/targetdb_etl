from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import anndata as ad
import numpy as np
import scanpy as sc 
import decoupler as dc
import gc
import math
import os
from pathlib import Path

class AnndatadirLoad(BaseLoader):
    """
    Load method for AnnData Objects.

    Notes:
    -----
    - This explicitly has only been used for AnnData Objects from the Sea-AD datasets. 
    - Developers wanting to extend this to other AnnData Objects should be aware this has not
    been tested for robustness across different datasets
    """

    def __init__(self, logger=None):
        """
        Initializes an AnndatadirLoad instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def load(self, dst, pg_hook, schema, data_name, table_name, header=0):
        """
        Performs loading of AnnData to PostgreSQL database

        AnnData objects are generally much too large to be loaded directly onto 
        a database. Instead, we pseudobulk the data. This function assumes that the
        destination is a folder containing h5ad files separated by donor. It
        then iterates through each file, and carries out pseudobulking by mean
        aggregation, grouping data by Subclass (i.e., cell type), and records
        the donor ID. Each of these pseudobulked DataFrames are then loaded
        onto Potgres.

        Args
        -----
        dst: str
            The destination as to where the extracted file(s) are stored.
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

        num_files = len(os.listdir(dst))

        self._logger.info(f"Loading all files in directory. {num_files} files to load")

        i = 1
        for file in os.listdir(dst):

        
            self._logger.info(f"Reading data in for file {file}")
            filepath = Path.joinpath(dst, file)
            adata = ad.io.read_h5ad(filepath)
            self._logger.info("Pseudobulking data")
            pdata = dc.pp.pseudobulk(
                    adata,
                    sample_col = "Donor ID",
                    groups_col = 'Subclass',
                    mode = 'mean'
                )
            pdata_matrix = pdata.to_df().transpose()
            col_names = [name.split('_')[1] for name in pdata_matrix.columns.values.tolist()]
            pdata_matrix = pdata_matrix.set_axis(col_names, axis=1)
            pdata_matrix.index.name = 'gene_name'
            pdata_matrix.reset_index(inplace=True)
            pdata_matrix["donor_id"] = [pdata.obs['Donor ID'][0] for _ in range(len(pdata_matrix.index))]
            self._logger.info(f"Loading data subset into {table_name}")
            pdata_matrix.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), schema=schema, if_exists='append', index=False)
            adata = None
            pdata = None
            pdata_matrix = None
            gc.collect()
            self._logger.info(f"Data file {file} successfully loaded. {num_files - i} files remaining to load")
            i += 1

            

        # sys.exit(1)
        

        # gene_idx = adata.var.index
        # gene_chunks = [gene_idx[i:i+100] for i in range(0, len(gene_idx), 100)]
        # i = 1
        # for chunk in gene_chunks:
        #     self._logger.info(f"Retrieving data chunk")
        #     adata_chunk = adata[:, chunk].to_memory()
        #     self._logger.info(f"Pseudobulking in process for subclass for chunk {i}")
        #     pdata = dc.pp.pseudobulk(
        #         adata_chunk,
        #         sample_col = "donor_id",
        #         groups_col = 'Subclass',
        #         mode = 'mean'
        #     )
        #     pdata_matrix = pdata.to_df().transpose()
        #     pdata_matrix["subclass"] = [pdata.obs['Subclass'][0] for _ in range(len(pdata_matrix.index))]
        #     pdata_matrix.index.name = 'gene_name'
        #     pdata_matrix.reset_index(inplace=True)
        #     col_names = [name.split('_')[0] for name in pdata_matrix.columns.values.tolist()]
        #     pdata_matrix = pdata_matrix.set_axis(col_names, axis=1)
        #     self._logger.info(f"Loading data into table {table_name}")
        #     self._logger.info(f"Data loaded for chunk {i}. {len(gene_chunks) - i} chunks remaining to load")
        #     adata_chunk = None
        #     pdata = None
        #     pdata_matrix = None
        #     gc.collect()
        #     i+=1
        self._logger.info("LOAD SUCCESSFUL")


# #print(pd.DataFrame(adata.X, index=adata.obs.index, columns=adata.var.index, chunksize = 1000))
# #print(adata[['GGTGATTAGGTCACTT-L8TX_210722_01_H06-1153814299'], ['ENSG00000000003']])
# #print(adata.chunk_X(select=100))
# #print(adata.var[adata.var['feature_type'] == 'protein_coding'].index)

# new_adata = adata[1:100].to_memory()
# print(new_adata.X)
# #print(np.log1p(adata.X))
# sc.pp.normalize_total(new_adata, target_sum=1e4)
# sc.pp.log1p(new_adata)
# print(new_adata.X)
# #for chunk in adata.chunked_(chunk_size = 1000):
# # for chunk, start, end in adata.chunked_X(chunk_size = 1000):
# #     #chunk_df = pd.DataFrame(chunk.toarray(), index=adata.obs.index[start:end], columns=adata.var.index)
# #     #dic = dict(zip(list(index=adaya)))
# #     # coo_format = chunk.tocoo()
# #     # df = pd.DataFrame({
# #     #     'obs_idx': coo_format.row,
# #     #     'var_idx': coo_format.col,
# #     #     'expr_value': coo_format.data
# #     # })
# #     # df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), if_exists='append', index=False)

# #     print(chunk)
# #     break
# adata.file.close()
