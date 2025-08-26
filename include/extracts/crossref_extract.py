from Bio import ExPASy, SwissProt
from include.extractManager.base_extracter import BaseExtracter
import pandas as pd
from retrying import retry

class CrossrefExtract(BaseExtracter):
    def __init__(self, logger=None):
        super().__init__(logger)
    def extract(self, src, dst, data_name):
        self._logger.info(f"Starting extraction of {data_name}.")
        uniprot_df = pd.read_csv(src, sep='\t')
        print(uniprot_df)
        uniprot_id = []
        database = []
        database_id = []
        chains_domains = []

        for uniprot in uniprot_df.iloc[:, 0]:
            record = self._fetch_uniprot_record(uniprot)
            for rec in vars(record)['cross_references']:
                if rec[0] == 'PDB':
                    uniprot_id.append(uniprot)
                    database.append(rec[0])
                    database_id.append(rec[1])
                    chains_domains.append(rec[4])
                elif rec[0] in ('InterPro', 'Pfam', 'PROSITE'):
                    uniprot_id.append(uniprot)
                    database.append(rec[0])
                    database_id.append(rec[1])
                    chains_domains.append(rec[2])
                break

        crossref_df = pd.DataFrame({
                                    'uniprot_id': uniprot_id,
                                    'database': database,
                                    'database_id': database_id,
                                    'chains_domains': chains_domains
        })

        print(crossref_df)
    @retry(stop_max_attempt_number=10)
    def _fetch_uniprot_record(self, uniprot):
        handle = ExPASy.get_sprot_raw(uniprot)
        record = SwissProt.read(handle)
        handle.close()
        return record