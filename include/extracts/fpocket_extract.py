from include.extractManager.base_extracter import BaseExtracter
from include.utils.util import make_destination_foler
import os
import subprocess
import glob
import shutil

class FpocketExtract(BaseExtracter):
    def __init__(self, logger=None):
        super().__init__(logger)
    def extract(self, src, dst, data_name):
        self._logger.info(f"Starting extraction of {data_name}.")
        self._logger.info("Multiple file extraction requires directory specification.")
        make_destination_foler(dst)
        self._logger.info("Iterating through all PDB files and executing fpocket")
        directory = os.fsencode(src)
        try:
            i = 59382
            num_pdbs = len(os.listdir(src))
            files = [file for file in os.listdir(src) if ".cif" in file]
            num_pdbs = len(files)
            for file in files[59382:len(files)]:
                pdb_code = file.split('.')[0]
                input_pdb = src + '/' + file
                # Run fpocket
                result = subprocess.run(
                    ["fpocket", "-f", input_pdb],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                # Check if the command was successful
                if result.returncode == 0:
                    print(f"fpocket for PDB {file} executed successfully.")
                    print("Output:\n", result.stdout)
                else:
                    print(f"fpocket execution for PDB {file} failed.")
                    print("Error:\n", result.stderr)
                self._logger.info(f"Executed fpocket for PDB code {pdb_code}")
                self._logger.info(f"{num_pdbs - i} PDBs remaining to run fpocket on")
                i += 1
            src_output = src + '/*_out'
            for path in glob.glob(src_output):
                print(path)
                shutil.move(path, dst) 
        except Exception as e:
            self._logger.error("Error incurred, please make sure pdb step has been run first or pdb files exist")
            self._logger.error(f"Caught exception: {e}")
            
        self._logger.info("EXTRACT SUCCESSFUL")