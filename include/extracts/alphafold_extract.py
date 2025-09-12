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
    """
    Extract method for AlphaFold resource

    This class defines the extraction process for AlphaFold data. It 
    handles downloading and preparing AlphaFold files and ensures that
    any '.pdb. file is properly gunzipped for downstream use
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
        Performs extracttion of AlphaFold data

        Extraction first checks that the folder for saving AlphaFold files
        exists, and if not, creates the directory. It then downloads the
        data using the TarExtract plugin and iterated through each pdb file
        to gunzip it 

        Args
        ---
        src: str
            The source location to the dataset
        dst: Path
            The destination as to where the extracted file(s) will be stored
        data_name: str
            A label identifying the step being carried out. Used for logging
        
        Notes
        -----
        - Currently supports `.pdb` files.
        """
        self._logger.info(f"Starting extraction of {data_name}.")
        self._logger.info("Multiple file extraction requires directory specification.")
        
        make_destination_foler(dst)
        downloader = TarExtract()
        downloader.extract(src, dst, data_name)
        self._logger.info("Gunzipping pdb files")
        for file in os.listdir(dst):
            print(file)
            if '.pdb' in file:
                filepath = str(dst) + '/' + file
                gunzip(filepath)

        
        
        self._logger.info("EXTRACT SUCCESSFUL")