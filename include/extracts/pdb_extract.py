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
    def __init__(self, logger=None):
        super().__init__(logger)
    def extract(self, src, dst, data_name):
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