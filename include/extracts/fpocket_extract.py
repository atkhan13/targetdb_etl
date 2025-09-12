from include.extractManager.base_extracter import BaseExtracter
from include.utils.util import make_destination_foler
import os
import subprocess
import glob
import shutil

class FpocketExtract(BaseExtracter):
    """
    Extract method for fpocket

    This class defines the extraction process for fpocket data. It
    calls the fpocket software on every file within the source folder
    which specifies where all pdb files are. This step cannot be run 
    without pdb files. therefore it is recommended to run this after
    the pdb step
    """
    def __init__(self, logger=None):
        """
        Initializes an FpocketExtract instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """

        super().__init__(logger)
    def extract(self, src, dst, data_name):
        """
        Performs extracttion of fpocket data

        Extraction first creates the the folder where fpocket 
        results will be saved to. It then iterates through every file
        in the source directory containing a '.cif' extention and runs fpocket
        on the file. Fpocket by default saves the fpocket file to the same
        directory as the source file, so the final step moves all the fpocket files
        into the destination directory. 

        Args
        ---
        src: str
            The source location to the pdb files
        dst: Path
            The destination as to where the extracted file(s) will be stored. Must be a directory
        data_name: str
            A label identifying the step being carried out. Used for logging
        
        Notes
        -----
        - This step is the longest step within the ETL pipeline to be carried out (over 2 weeks continuous runtime)
        - Try paralellizing this step instead or avoid re-running this step often.
        """
        self._logger.info(f"Starting extraction of {data_name}.")
        self._logger.info("Multiple file extraction requires directory specification.")
        make_destination_foler(dst)
        self._logger.info("Iterating through all PDB files and executing fpocket")
        directory = os.fsencode(src)
        try:
            i = 1
            num_pdbs = len(os.listdir(src))
            files = [file for file in os.listdir(src) if ".cif" in file]
            num_pdbs = len(files)
            for file in files:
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