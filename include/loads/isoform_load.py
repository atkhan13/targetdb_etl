from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import statistics

class IsoformLoad(BaseLoader):
    def __init__(self, logger=None):
        super().__init__(logger)
    def load(self, dst, pg_hook, data_name, table_name, header=0):
        metadata_path = "/usr/local/airflow/staging_input/isoform_metadata.txt"
        metadata = pd.read_csv(metadata_path, sep="\t")
        # samp_ids_keep = metadata[metadata['SMTSD'].isin(['Brain - Cerebellum', 'Brain- Cerebellar Hemisphere', 'Heart - Left Ventricle', 'Liver', 'Kidney - Medulla', 'Kidney - Cortex', 'Brain - Hypothalamus',
        # 'Brain - Caudate (basal ganglia)', 'Brain - Nucleus accumbens (basal ganglia)', 'Brain - Amyglada', 'Brain - Spinal cord (cervical c-1)', 'Brain - Putamen (basal ganglia)', 'Brain - Substantia nigra',
        # 'Brain - Hippocampus', 'Brain - Hippocampus', 'Brain - Anterior qcingulate cortex (BA24)', 'Brain - Frontal Cortex (BA9)', 'Heart - Atrial Appendage', 'Brain - Cortex'])]['SAMPID'].tolist()
        
        
        # data = pd.read_csv(dst, sep='\t', header=header, usecols = ['GTEX-13NZA-0826-SM-F1C14'])
        # print(data)

        self._logger.info(f"Starting load of {data_name} to {table_name} table")
        
        self._logger.info("Reading data in")
        # #data = pd.read_csv(dst, sep='\t', header=header, compression='gzip')
        # chunksize = 1000
        column_names = ['Brain - Cerebellum', 'Brain - Cerebellar Hemisphere', 'Heart - Left Ventricle', 'Liver', 'Kidney - Medulla', 'Kidney - Cortex', 'Brain - Hypothalamus',
            'Brain - Caudate (basal ganglia)', 'Brain - Nucleus accumbens (basal ganglia)', 'Brain - Amygdala', 'Brain - Spinal cord (cervical c-1)', 'Brain - Putamen (basal ganglia)', 'Brain - Substantia nigra',
            'Brain - Hippocampus', 'Brain - Hippocampus', 'Brain - Anterior cingulate cortex (BA24)', 'Brain - Frontal Cortex (BA9)', 'Heart - Atrial Appendage', 'Brain - Cortex']
        
        ids_keep = ['transcript_id', 'gene_id']
        for chunk in pd.read_csv(dst, sep='\t', header=header, chunksize=100):
            metadata_in_isoforms = metadata[metadata['SAMPID'].isin(chunk.columns)]
            samp_ids_keep = metadata_in_isoforms[metadata_in_isoforms['SMTSD'].isin(column_names)]['SAMPID'].tolist()
            #samp_ids_keep = metadata_in_isoforms[metadata_in_isoforms['SMTSD'].isin(['Heart - Left Ventricle', 'Liver', 'Kidney - Medulla', 'Kidney - Cortex', 'Heart - Atrial Appendage'])]['SAMPID'].tolist()
            ids_keep = ids_keep + samp_ids_keep
            break
        

        self._logger.info("Loading data in chunks and conducting calculation of median expression of needed tissues of interest as dataset is too large to load completely raw")
        for chunk in pd.read_csv(dst, sep='\t', compression='gzip', header=header, usecols = ids_keep, chunksize=1000):
            df = pd.DataFrame({'transcript_id' : chunk['transcript_id'],
                                'gene_id': chunk['gene_id']})

            metadata_in_isoforms = metadata[metadata['SAMPID'].isin(chunk.columns)]
            for col in column_names:
                samp_ids =  metadata_in_isoforms[metadata_in_isoforms['SMTSD'].isin([col])]['SAMPID']
                df[col] = chunk[samp_ids].median(axis='columns')
            df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), if_exists='append', index=False)
        
        self._logger.info("LOAD SUCCESSFUL")