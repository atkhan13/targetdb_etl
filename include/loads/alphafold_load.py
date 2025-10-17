from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import Bio.PDB
import sys
import Bio.SeqRecord
from Bio.PDB import PDBParser
from Bio.PDB.parse_pdb_header import parse_pdb_header
from collections import defaultdict
import os
import statistics

class AlphafoldLoad(BaseLoader):
    """
    Load method for AlphaFold Resource

    """

    def __init__(self, logger=None):
        """
        Initializes an AlphaFoldLoad instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def load(self, dst, pg_hook, schema, data_name, table_name, header=0):
        """
        Performs loading of AlphaFold data to PostgreSQL database

        Loading iterates through every file in the destination folder, gets
        the metadata for the file, and loads it into the appropriate table.

        Args
        -----
        dst: str
            The destination as to where the extracted files are stored. Must be a directory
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
        self._logger.info("Iterating through each PDB code and loading relevant data")
        alphafold_files = [file for file in os.listdir(dst) if '.pdb' in file]
        num_alphafold = len(alphafold_files)
        i = 1
        for file in alphafold_files:
            self._logger.info(f"Loading from file {file}")
            uniprot_code, f = file.split('-')[1], file.split('-')[2]
            uniprot_file = str(dst) + '/' + file
            df = self.get_metadata(uniprot_code, uniprot_file, f)
            df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), schema=schema, if_exists='append', index=False)
            self._logger.info(f"Loaded uniprot id {uniprot_code}")
            self._logger.info(f"{num_alphafold - i} AlphaFold files remaining to load")
            i += 1
        self._logger.info("LOAD SUCCESSFUL")
    
    def get_metadata(self, uniprot_code, pdb_path, fragment):
        """
        Function to get the metadata from an AlphaFold file

        Args
        -----
        uniprot_code: str
            Uniprot code of target for the file
        pdb_path: str
            String to define the path to the path of the AlphaFold file
        fragment: str
            AlphaFold fragment for the uniprot code. A single uniprot code might have multiple
            AlphaFold files as the data is separated into fragments. Here we specify the fragment.
        
        Returns
        -----
        DataFrame of metadata details
        """
        
        parser = PDBParser(QUIET=True)
        structure = parser.get_structure(uniprot_code, pdb_path)
        uniprot_id = []
        fragment_num = []
        model_id = []
        chain_id = []
        total_residues = []
        high_conf = []
        high_coverage = []
        low_conf = []
        low_coverage = []
        disordered = []
        disordered_coverage = []
        mean_plddt = []
        mean_pred = []
        for model in structure:
            for chain in model:
                plddt_scores = []
                for residue in chain:
                    bfactor = residue['CA'].get_bfactor()
                    plddt_scores.append(bfactor)
                if not plddt_scores:
                    continue
                uniprot_id.append(uniprot_code)
                fragment_num.append(fragment)
                model_id.append(model.id)
                chain_id.append(chain.id)
                total = len(plddt_scores)
                total_residues.append(total)
                high = sum(1 for score in plddt_scores if score >= 70)
                low = sum(1 for score in plddt_scores if score < 70 and score >= 50)
                dis = sum(1 for score in plddt_scores if score < 50)
                cov_high = high / total * 100
                cov_low = low / total * 100
                cov_dis = dis / total * 100
                high_conf.append(high)
                high_coverage.append(cov_high)
                low_conf.append(low)
                low_coverage.append(cov_low)
                disordered.append(dis)
                disordered_coverage.append(cov_dis)
                mean = statistics.mean(plddt_scores)
                if mean > 90:
                    mean_pred.append('High')
                elif mean >= 70 and mean <= 90:
                    mean_pred.append('Good')
                else:
                    mean_pred.append("Low")
                mean_plddt.append(mean)
        
        # print(uniprot_id)
        # print(model_id)
        # print(chain_id)
        # print(total_residues)
        # print(mean_plddt)
        
        return pd.DataFrame({'uniprot_id': uniprot_id,
                            'fragment_number': fragment_num,
                            'model_id': model_id,
                            'chain_id': chain_id,
                            'sequence_length': total_residues,
                            'mean_plddt_score': mean_plddt,
                            'mean_accuracy': mean_pred,
                            'high_confidence_residues': high_conf,
                            'coverage_high_confidence_residues': high_coverage,
                            'low_confidence_residues': low_conf,
                            'coverage_low_confidence_residues': low_coverage,
                            'disordered_residues': disordered,
                            'coverage_disordered_residues': disordered_coverage})
                
            

                






                             

                
                    
