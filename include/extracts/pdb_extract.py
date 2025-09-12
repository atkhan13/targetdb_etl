from include.extractManager.base_extracter import BaseExtracter
#from logging import Logger
import gzip
import pandas as pd
import urllib
import shutil
import requests
from include.extracts.http_extract import HttpExtract
from pathlib import Path
import os
from include.utils.util import make_destination_foler
from sh import gunzip


class PdbExtract(BaseExtracter):
    """
    Extract method for PDB resource

    This class defines the extraction process for PDB data. It retrieves all PDB codes
    for humans and copies the corresponding file to the destination folder for
    downsteam use

    Notes
    ---
    - The current version of PdbExtract extract the files from an internal server which hosts 
    all pdb files to avoid computational effort redownloading these files
    - Developers that do not host these files internally must download these files (the http_extract method can be used
    to help achieve this)
    """

    def __init__(self, logger=None):
        """
        Initializes an AlphaFoldExtract instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """

        super().__init__(logger)
    def extract(self, src, dst, data_name):
        """
        Performs extraction of PDB data.

        Extraction first makes the destination folder to save PDB files to.
        It then gets all human PDB codes and iterates through each of these codes
        to make a copy of the '.cif' file from the internal source to the destination
        folder. Finally, the extract methods gunzips the file for downstream uses

        Args
        ---
        src: str
            The source location to the internal PDB files
        dst: Path
            The destination as to where the extracted file(s) will be stored. Must be a folder
        data_name: str
            A label identifying the step being carried out. Used for logging

        """
        self._logger.info(f"Starting extraction of {data_name}.")
        self._logger.info("Multiple file extraction requires directory specification.")
        make_destination_foler(dst)
        self._logger.info("Extracting all PDBs with human structures")
        pdb_ids = self.get_human_pdbs()
        self._logger.info("Iterating through all PDBs and extracting mmCIF file")
        i = 1
        for pdb in pdb_ids:
            pdb_file = src + '/' + pdb[1:3].lower() + '/' + pdb.lower() + '.cif.gz'
            pdb_dst = str(dst) + '/' + pdb + '.cif.gz'
            shutil.copy(pdb_file, pdb_dst)
            gunzip(pdb_dst)
            if i%100 == 0:
                self._logger.info(f'PDBs remaining to extract: {len(pdb_ids) - i}')
            i += 1
        
        self._logger.info("EXTRACT OF ALL RELEVANT PDBS SUCCESSFUL")

    def get_human_pdbs(self):
        """
        A funciton to get all PDB codes for human structures

        Uses the PDB API query to extract the relevant data.

        Returns
        -----
        An array of PDB codes
        """
        
        url = "https://search.rcsb.org/rcsbsearch/v2/query?json"
        all_ids = []
        rows_per_page = 10000
        start = 0

        while True:
            query = {
                "query": {
                    "type": "terminal",
                    "service": "text",
                    "parameters": {
                        "attribute": "rcsb_entity_source_organism.taxonomy_lineage.id",
                        "operator": "exact_match",
                        "value": "9606"
                    }
                },
                "request_options": {
                    "paginate": {
                        "start": start,
                        "rows": rows_per_page
                    }
                },
                "return_type": "entry"
            }

            response = requests.post(url, json=query)
            response.raise_for_status()
            data = response.json()

            batch = [entry['identifier'] for entry in data.get("result_set", [])]
            if not batch:
                break

            all_ids.extend(batch)
            print(f"Fetched {len(batch)} IDs (total so far: {len(all_ids)})")

            if len(batch) < rows_per_page:
                break
            start += rows_per_page

        return all_ids