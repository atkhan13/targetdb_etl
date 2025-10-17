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


class PdbLoad(BaseLoader):
    """
    Load method for PDB resource
    """

    def __init__(self, logger=None):
        """
        Initializes an PdbLoad instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def load(self, dst, pg_hook, schema, data_name, table_name, header=0):
        """ 
        Performs loading of PDB data to PostgreSQL database.

        Loading iterates through all files in listed destination directory
        and calls get_df function which extract relevant summary information from .cif files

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
        num_pdbs = len(os.listdir(dst))
        i = 1
        for file in os.listdir(dst):
            self._logger.info(f"Loading from file {file}")
            pdb_code = file.split('.')[0]
            pdb_file = str(dst) + '/' + file
            records = self.get_df(pdb_code, pdb_file)
            for item in records:
                df = pd.DataFrame.from_records(item)
                df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), schema=shcema, if_exists='append', index=False)
            self._logger.info(f"Loaded PDB {pdb_code}")
            self._logger.info(f"{num_pdbs - i} PDBs remaining to load")
            i += 1
        self._logger.info("LOAD SUCCESSFUL")
    
    def get_df(self, pdb_code, pdb_file):
        """
        Extracts information from PDB files to be loaded into PostgreSQL database

        Args
        ---
        pdb_code: str
        pdb_file: str
            Path to pdb file
        
        Returns
        ---
        Record containing information extracted from PDB file
        """
        mmcifparser = Bio.PDB.MMCIFParser(QUIET=True)
        struct = mmcifparser.get_structure(pdb_code, pdb_file)

        mmcif_dict = mmcifparser._mmcif_dict
        
        ref_data = zip(
            mmcif_dict["_struct_ref.id"],
            mmcif_dict["_struct_ref.entity_id"],
            mmcif_dict["_struct_ref.db_name"],
            mmcif_dict["_struct_ref.db_code"]
        )

        method = mmcif_dict.get("_exptl.method", ["Unknown"])[0]
        resolution = mmcif_dict.get("_refine.ls_d_res_high", ["NA"])[0]
        resolution = None if resolution == '.' else float(resolution) if resolution != "NA" else None

        entity_to_uniprot = {
            entity_id: {"uniprot_id": db_code, "accession_id": db_accession, 'ref_id': ref_id}
            for ref_id, entity_id, db_name, db_code, db_accession in zip(
                mmcif_dict["_struct_ref.id"],
                mmcif_dict["_struct_ref.entity_id"],
                mmcif_dict["_struct_ref.db_name"],
                mmcif_dict["_struct_ref.db_code"],
                mmcif_dict["_struct_ref.pdbx_db_accession"]
            ) if db_name == "UNP"
        }

        # Map chain to entity
        chain_to_entity = dict(zip(
            [mmcif_dict["_atom_site.auth_asym_id"]] if isinstance(mmcif_dict["_atom_site.auth_asym_id"], str) else mmcif_dict["_atom_site.auth_asym_id"],
            [mmcif_dict["_atom_site.label_entity_id"]] if isinstance(mmcif_dict["_atom_site.label_entity_id"], str) else mmcif_dict["_atom_site.label_entity_id"]
        ))

        auth_id = [mmcif_dict["_atom_site.auth_asym_id"]] if isinstance(mmcif_dict["_atom_site.auth_asym_id"], str) else mmcif_dict["_atom_site.auth_asym_id"]
        entity_id = [mmcif_dict["_atom_site.label_entity_id"]] if isinstance(mmcif_dict["_atom_site.label_entity_id"], str) else mmcif_dict["_atom_site.label_entity_id"]

        # Group chains by entity
        entity_chains = defaultdict(set)
        for chain, entity in zip(auth_id, entity_id):
            entity_chains[entity].add(chain)

        # Entity → canonical sequence
        entity_sequences = {
            eid: seq.replace(" ", "").replace("\n", "")
            for eid, seq in zip(
                mmcif_dict["_entity_poly.entity_id"],
                mmcif_dict["_entity_poly.pdbx_seq_one_letter_code_can"]
            )
        }

        alignment_data = list(zip(
            mmcif_dict["_struct_ref_seq.ref_id"],
            mmcif_dict["_struct_ref_seq.pdbx_strand_id"],
            mmcif_dict["_struct_ref_seq.pdbx_auth_seq_align_beg"],
            mmcif_dict["_struct_ref_seq.pdbx_auth_seq_align_end"],
            mmcif_dict["_struct_ref_seq.db_align_beg"],
            mmcif_dict["_struct_ref_seq.db_align_end"]
        ))

        records = []
        for entity_id, uniprot_info in entity_to_uniprot.items():
            len_full_seq = len(entity_sequences.get(entity_id, None))
            start_num = []
            stop_num = []
            chains = entity_chains.get(entity_id, [])
            for r_id, chain_id, struct_start, struct_end, db_start, db_end in alignment_data:
                try:
                    if chain_id in chains:
                        start_num.append(int(db_start))
                        stop_num.append(int(db_end))
                except Exception as e:
                    continue
        
            if not start_num or not stop_num:
                self._logger.error(f"no start or stop found for pdb code {pdb_code}")
                sys.exit(1)
            
            record = {"pdb_code": [pdb_code],
                                    "accession_id": [uniprot_info["accession_id"]],
                                    "technique": [method],
                                    "resolution": [resolution],
                                    "chain": [','.join(chains)],
                                    "n_residues": [len_full_seq],
                                    "start_pos": [str(start_num[0])] if len(set(start_num)) == 1 else [','.join(str(num) for num in start_num)],
                                    "stop_pos": [str(stop_num[0])] if len(set(stop_num)) == 1 else [','.join(str(num) for num in stop_num)]}
            records.append(record)
        return records
            

                             

                
                    
