from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import subprocess
import os
from pathlib import Path
import glob

class FpocketLoad(BaseLoader):
    def __init__(self, logger=None):
        super().__init__(logger)
    def load(self, dst, pg_hook, data_name, table_name, header=0):
        self._logger.info(f"Starting load of {data_name} to {table_name} table")

        for folder in os.listdir(dst):
            print(folder)
            folder_path = str(dst) + '/' + folder
            search_pattern = folder_path + '/*_info.txt'
            file = glob.glob(search_pattern)
            for file in glob.glob(search_pattern):
                pdb_id = folder.replace('_out', '')
                with open(file, 'r') as pocket_info:
                    start = True
                    data_line = []
                    for line in pocket_info:
                        line_strip = line.strip()
                        line_sep = line_strip.split(':')
                        if 'Pocket' in line_sep[0]:
                            data_line.append(line_sep[0])
                        elif len(line_sep) == 1:
                            data_line = [l.strip() for l in data_line]
                            data_line_fmt = [float(data_line[i]) for i in range(1, len(data_line))]
                            data_line_fmt.insert(0, data_line[0])
                            data_line_fmt.insert(0, pdb_id)
                            #data_line = [l.replace('\t', '') for l in data_line]
                            if len(data_line_fmt) != 21:
                                data_line = []
                                continue
                            df = pd.DataFrame([data_line_fmt], columns = ['pdb_id', 'pocket_num', 'score', 'druggability_scor',
                                                                        'num_alpha_spheres', 'total_sasa', 'polar_sasa', 'apolar_sasa',
                                                                        'volume', 'mean_local_hydrophobic_density', 'mean_alpha_sphere_radius',
                                                                        'mean_alpha_sphere_solvent_access', 'apolar_alpha_sphere_proportion',
                                                                        'hydrophobicity_score', 'volume_score', 'polarity_score', 'charge_score',
                                                                        'proportion_of_polar_atoms', 'alpha_sphere_density', 
                                                                        'cent_mass_alpha_sphere_max_dist', 'flexibility'])
                            print(df)
                            df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), if_exists='append', index=False)
                            data_line = []
                        else:
                            data_line.append(line_sep[1])