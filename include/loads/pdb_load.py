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
    def __init__(self, logger=None):
        super().__init__(logger)
    def load(self, dst, pg_hook, data_name, table_name, header=0):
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
                df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), if_exists='append', index=False)
            self._logger.info(f"Loaded PDB {pdb_code}")
            self._logger.info(f"{num_pdbs - i} PDBs remaining to load")
            i += 1
        self._logger.info("LOAD SUCCESSFUL")
    
    def get_df(self, pdb_code, pdb_file):
        # print(pdb_code)
        # print(pdb_file)
        mmcifparser = Bio.PDB.MMCIFParser(QUIET=True)
        struct = mmcifparser.get_structure(pdb_code, pdb_file)

        mmcif_dict = mmcifparser._mmcif_dict
        # print(mmcif_dict["_struct_ref.db_name"])
        # print(mmcif_dict["_struct_ref.pdbx_db_accession"])
        # print(mmcif_dict["_struct_ref.entity_id"])
        # print(mmcif_dict["_struct_ref_seq.pdbx_auth_seq_align_beg"])
        # print(mmcif_dict["_struct_ref_seq.pdbx_auth_seq_align_end"])
        # print(mmcif_dict["_struct_ref_seq.db_align_beg"])
        # print(mmcif_dict["_struct_ref_seq.db_align_end"])
        # print(mmcif_dict["_struct_ref_seq.pdbx_strand_id"])
        
        ref_data = zip(
            mmcif_dict["_struct_ref.id"],
            mmcif_dict["_struct_ref.entity_id"],
            mmcif_dict["_struct_ref.db_name"],
            mmcif_dict["_struct_ref.db_code"]
        )

        method = mmcif_dict.get("_exptl.method", ["Unknown"])[0]
        resolution = mmcif_dict.get("_refine.ls_d_res_high", ["NA"])[0]
        resolution = None if resolution == '.' else float(resolution) if resolution != "NA" else None

        # print(method)
        # print(resolution)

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
        # print(entity_to_uniprot)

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
        # print(entity_chains)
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

        # print(mmcif_dict["_struct_ref_seq.ref_id"])
        # print(mmcif_dict["_struct_ref_seq.pdbx_strand_id"])
        # print(mmcif_dict["_struct_ref_seq.pdbx_auth_seq_align_beg"])
        # print(mmcif_dict["_struct_ref_seq.pdbx_auth_seq_align_end"])
        # print(mmcif_dict["_struct_ref_seq.db_align_beg"])
        # print(mmcif_dict["_struct_ref_seq.db_align_end"])
        # print(entity_to_uniprot)
        # print(mmcif_dict["_atom_site.auth_asym_id"])
        # print(mmcif_dict["_atom_site.label_entity_id"])
        # print( mmcif_dict["_atom_site.label_asym_id"])
        records = []
        for entity_id, uniprot_info in entity_to_uniprot.items():
            len_full_seq = len(entity_sequences.get(entity_id, None))
            # print(uniprot_info)
            start_num = []
            stop_num = []
            chains = entity_chains.get(entity_id, [])
            for r_id, chain_id, struct_start, struct_end, db_start, db_end in alignment_data:
                # print(r_id)
                # print(struct_start)
                # print(struct_end)
                # print(db_start)
                # print(db_end)
                # if r_id == uniprot_info["ref_id"]:
                #     try:
                #         if chain_id in chains:
                #             start_num.append(int(db_start))
                #             stop_num.append(int(db_end))
                #     except Exception as e:
                #         continue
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
            # if len(set(start_num)) == 1:
            #     if len(set(stop_num)) == 1:
            #         start = start_num[0]
            #         stop = stop_num[0]
            #         records = {"pdb_code": [pdb_code],
            #                         "accession_id": [uniprot_info["accession_id"]],
            #                         "technique": [method],
            #                         "resolution": [resolution],
            #                         "chain": [','.join(chains)],
            #                         "n_residues": [len_full_seq],
            #                         "start_pos": [start],
            #                         "stop_pos": [stop]}
            #         return records   
            #     else:
            #         self._logger.error(f"stop residue don't match between chains for pdb code {pbd_code}")
            #         sys.exit(1)
            # else:
            #     self._logger.error(f"Start residues don't match between chains for pdb code {pdb_code}")
            #     sys.exit(1)
        return records
            

                             

                
                    
