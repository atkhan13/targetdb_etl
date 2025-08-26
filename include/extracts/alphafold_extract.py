from include.extractManager.base_extracter import BaseExtracter
#from logging import Logger
import gzip
import pandas as pd
import shutil
from Bio.PDB.alphafold_db import get_predictions
from include.utils.util import make_destination_foler
from include.extracts.tar_extract import TarExtract
from pathlib import Path
import os
from sh import gunzip

class AlphafoldExtract(BaseExtracter):
    def __init__(self, logger=None):
        super().__init__(logger)
    def extract(self, src, dst, data_name):
        self._logger.info(f"Starting extraction of {data_name}.")
        self._logger.info("Multiple file extraction requires directory specification.")
        # make_destination_foler(dst)
        # downloader = TarExtract()
        # downloader.extract(src, dst, data_name)
        self._logger.info("Gunzipping pdb files")
        for file in os.listdir(dst):
            print(file)
            if '.pdb' in file:
                filepath = str(dst) + '/' + file
                gunzip(filepath)

        
        
        self._logger.info("EXTRACT SUCCESSFUL")