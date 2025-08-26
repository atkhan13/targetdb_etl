from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import sqlite3
import pandas as pd
import xml.etree.ElementTree as ET
import io

class SprotLoad(BaseLoader):
    def __init__(self, logger=None):
        super().__init__(logger)
    def load(self, dst, pg_hook, data_name, table_name, header=0):
        self._logger.info(f"Starting load of {data_name} to {table_name} table")
        
        self._logger.info("Reading data in")
        # rows = []

        # # iterparse yields elements one by one
        # context = ET.iterparse(dst, events=("end",))
        # for event, elem in context:
        #     if elem.tag == 'entry':  # replace 'entry' with your repeating element
        #         row_data = {}
        #         for child in elem:
        #             row_data[child.tag] = child.text
        #         rows.append(row_data)
                
        #         # Clear the element to free memory
        #         elem.clear()

        # df = pd.DataFrame(rows)
        # print(df)
        i = 0
        ac = ''
        in_seq = False
        seq = ''
        seq_length = '0 AA'

        uniprot_id = []
        database = []
        database_id = []
        database_val = []
        found_ac = False
        with open(dst, 'r') as file:
            for line in file:
                line = line.strip()
                print(line)
                if line.startswith('//'):
                    in_seq = False
                    found_ac = False
                    seq = seq.replace(' ','')
                    uniprot_id.append(ac)
                    database.append('SEQUENCE')
                    database_id.append(seq_length)
                    database_val.append(seq)
                    seq = ''
                if in_seq:
                    seq += line
                if 'AC   ' in line and found_ac == False:
                    ac = line.split('   ')[1].replace(';', '')
                    found_ac = True
                if 'SQ   ' in line:
                    in_seq = True
                    seq_length = line.split('   ')
                    seq_length = seq_length[2].split('; ')[0]
                if 'DR   ' in line:
                    ref = line.split('   ')
                    ref = ref[1].split('; ')
                    if ref[0] in ['Pfam', 'InterPro']:
                        uniprot_id.append(ac)
                        database.append(ref[0])
                        database_id.append(ref[1])
                        database_val.append(ref[2].replace('.', ''))
                    if ref[0] == 'PDB':
                        uniprot_id.append(ac)
                        database.append(ref[0])
                        database_id.append(ref[1])
                        database_val.append(ref[4].replace('.', ''))
                if i % 1000 == 0:
                    print(len(uniprot_id))
                    print(len(database))
                    print(len(database_id))
                    print(len(database_val))
                i +=1
        
        print(len(uniprot_id))
        print(len(database))
        print(len(database_id))
        print(len(database_val))

        df = pd.DataFrame({
            'uniprot_id': uniprot_id,
            'database': database,
            'database_id': database_id,
            'database_val': database_val
        })

        df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), if_exists='replace', index=False, chunksize=10000)
