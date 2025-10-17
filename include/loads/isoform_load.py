from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import statistics

class IsoformLoad(BaseLoader):
    """
    Load method for HPA Isoform resource
    """
    def __init__(self, logger=None):
        """
        Initializes an IsoformLoad instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def load(self, dst, pg_hook, schema, data_name, table_name, metadata_path, header=0):
        """
        Performs loading of fpocket data to PostgreSQL database

        Isoform data is too large to load all data points. Instead we take only the information from regions of interest:
        The brain, the heart, and the kidney. This method manually mentions the columns of interest to extract information
        from, and interates through the raw resource in chunks to keep only the information from the regions of interest. The median
        expression for each region is calculated instead of loading the raw data directly, as the latter is too large.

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
        metadata_path: str
            String defining the path to the metadata file

        Notes
        ---
        - The first loop is to determine which ids in the metadata are for the samples of interest. 
        - In the second for loop, they columns are the sample IDs and each row is a gene id with the expression value
        for that sample ID. Because of this, we can load the data frame in chunks and for each transcript_id we get the median
        value for the region of interest
        - Developers looking to capture the isoform data for more regions are encouraged to add these columns to the column names.
        These column_names must match the column names in the raw file.
        """

        metadata = pd.read_csv(metadata_path, sep="\t")
        self._logger.info(f"Starting load of {data_name} to {table_name} table")
        
        self._logger.info("Reading data in")

        column_names = ['Brain - Cerebellum', 'Brain - Cerebellar Hemisphere', 'Heart - Left Ventricle', 'Liver', 'Kidney - Medulla', 'Kidney - Cortex', 'Brain - Hypothalamus',
            'Brain - Caudate (basal ganglia)', 'Brain - Nucleus accumbens (basal ganglia)', 'Brain - Amygdala', 'Brain - Spinal cord (cervical c-1)', 'Brain - Putamen (basal ganglia)', 'Brain - Substantia nigra',
            'Brain - Hippocampus', 'Brain - Hippocampus', 'Brain - Anterior cingulate cortex (BA24)', 'Brain - Frontal Cortex (BA9)', 'Heart - Atrial Appendage', 'Brain - Cortex']
        
        ids_keep = ['transcript_id', 'gene_id']
        #We get the sample IDs in our dataset of interest. We cannot directly get the sample ids from the metadata because some sample ids
        #will not exist in the dataset. By looking at the sample ids in the dataframe first we can then pass this onto the usecols variable
        #in pd.read_csv to only load the columns we need and speed up the process of loading the dataframe
        for chunk in pd.read_csv(dst, sep='\t', header=header, chunksize=100):
            metadata_in_isoforms = metadata[metadata['SAMPID'].isin(chunk.columns)]
            samp_ids_keep = metadata_in_isoforms[metadata_in_isoforms['SMTSD'].isin(column_names)]['SAMPID'].tolist()
            #We only need to iterate through this once to get the ids we need because the sample ids in the dataframe are the columns
            #which we then match to the sample ids in the metadata to get those in the regions of interest. 
            ids_keep = ids_keep + samp_ids_keep
            break
        

        self._logger.info("Loading data in chunks and conducting calculation of median expression of needed tissues of interest as dataset is too large to load completely raw")
        for chunk in pd.read_csv(dst, sep='\t', compression='gzip', header=header, usecols=ids_keep, chunksize=1000):
            df = pd.DataFrame({'transcript_id' : chunk['transcript_id'],
                                'gene_id': chunk['gene_id']})
            metadata_in_isoforms = metadata[metadata['SAMPID'].isin(chunk.columns)]
            for col in column_names:
                samp_ids =  metadata_in_isoforms[metadata_in_isoforms['SMTSD'].isin([col])]['SAMPID']
                df[col] = chunk[samp_ids].median(axis='columns')
            df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), schema=schema, if_exists='append', index=False)
        
        self._logger.info("LOAD SUCCESSFUL")