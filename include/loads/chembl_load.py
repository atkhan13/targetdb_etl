from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import sqlite3

class ChemblLoad(BaseLoader):
    """
    Load method for ChEMBL resource

    The ChEMBL bioactivity resource contains far too many data points to be loaded
    directly onto Postgres. Instead, we filter for data points coming from Homo sapiens, 
    with a confidence score > 7, and with a pchembl value > 6.5 as to only include
    datapoints with high confidence in being active and therefore relevant to display

    """
    def __init__(self, logger=None):
        """
        Initializes an ChemblLoad instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def load(self, dst, pg_hook, schema, data_name, table_name, header=0):
        """
        Performs loading of ChEMBL data to PostgreSQL database

        ChEMBL resource is a SQLite database. This method creates a query
        which joins the relevant tables from this database and filters for 
        the appropriate data points. Developers are encouraged to look
        at the ChEMBL database Schema documentation to better understand
        each of the tables referenced in this query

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
        
        self._logger.info("Reading data in")
        con = sqlite3.connect(dst)
        cursor = con.cursor()
        
        query = """WITH ranked_activity AS (SELECT MD.chembl_id, CS.standard_inchi, CS.standard_inchi_key, CS.canonical_smiles, CR.compound_key, AC.molregno, AC.type AS standard_type, AC.action_type, AC.standard_relation, AC.standard_value, AC.standard_units, AC.pchembl_value, AC.activity_comment, 
                                            AY.chembl_id AS assay_chembl_id,  AY.description AS assay_description, BO.label AS bao_label, AY.assay_organism,
                                            TD.chembl_id as target_chembl_id, TD.organism AS target_organism, TD.target_type, DOC.chembl_id AS document_chembl_id, SRC.src_description AS source_description
                                        FROM activities AS AC
                                        INNER JOIN assays AS AY
                                          ON AC.assay_id = AY.assay_id
                                        INNER JOIN bioassay_ontology AS BO
                                            ON AY.bao_format = BO.bao_id
                                        INNER JOIN target_dictionary AS TD 
                                            ON AY.tid = TD.tid
                                        INNER JOIN docs AS DOC
                                            ON DOC.doc_id = AC.doc_id
                                        INNER JOIN source as SRC
                                            ON SRC.src_id = DOC.src_id
                                        INNER JOIN compound_records AS CR
                                            ON AC.record_id = CR.record_id
                                        LEFT JOIN compound_structures AS CS
                                            ON AC.molregno = CS.molregno
                                        INNER JOIN molecule_dictionary AS MD
                                            ON MD.molregno = AC.molregno
                                        WHERE td.organism = 'Homo sapiens'
                                        AND AY.confidence_score > 7
                                        AND AC.pchembl_value > 6.5)

                    SELECT * FROM ranked_activity;"""

        #query = """SELECT DISTINCT assay_type, assay_desc FROM assay_type"""
        
        df = pd.read_sql_query(query, con)
        self._logger.info('Loading data into table')
        df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), schema=schema, if_exists='replace', index=False, chunksize=1000)
        con.close()
        self._logger.info('LOAD SUCCESSFUL')
