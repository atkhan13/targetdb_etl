from include.loadManager.base_loader import BaseLoader
#from logging import Logger
import gzip
import pandas as pd
import gc 


class UniprotLoad(BaseLoader):
    """
    Load method for Uniprot resource
    """
    def __init__(self, logger=None):
        """
        Initializes a UniprotLoad instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """
        super().__init__(logger)
    def load(self, dst, pg_hook, schema, data_name, table_name, header=0):
        """
        Performs loading of Uniprot data to PostgreSQL database

        Method loads data into a DataFrame and adds additional columns to help keep track of the count
        of certain properties, such as number of isoforms, number of variants etc. This is to avoid computational
        effort downstream to calculate these properties on the fly. 

        Args
        -----
        dst: str
            The destination as to where the extracted files are stored
        pg_hook: PostgresHook
            Interacts with Postgres
        schema: str
            Name of schema in Postgres database to load table to
        data_name: str
            A label identifying the step being carried out. Used for logging
        table_name: str
            Name of the table to load data onto in PostgreSQL database
        """
        self._logger.info(f"Starting load of {data_name} to {table_name} table")
        
        self._logger.info("Parsing number of isoforms, variants, and DNA Binds")

        df = pd.read_csv(dst, sep='\t', header=header)
        num_isoforms = [0 if isinstance(text, float) else int(text.split(';')[1].split('=')[1]) if "Named isoforms=" in text else 0 for text in df['Alternative products (isoforms)']]
        variants = [[] if isinstance(text, float) else text.split('VARIANT ') for text in df['Natural variant']]
        dna_binds = [[] if isinstance(text, float) else text.split('DNA_BIND ') for text in df['DNA binding']]
        domains = [[] if isinstance(text, float) else text.split('DOMAIN ') for text in df['Domain [FT]']]
        active_sites = [[] if isinstance(text, float) else text.split('ACT_SITE ') for text in df['Active site']]
        binding_sites = [[] if isinstance(text, float) else text.split('BINDING ') for text in df['Binding site']]
        mutagens = [[] if isinstance(text, float) else text.split('MUTAGEN ') for text in df['Mutagenesis']]
        num_publications = [0 if isinstance(text, float) else len(text.split('; ')) for text in df['DOI ID']]
        num_variants = []
        num_dna_binds = []
        num_active_sites = []
        num_binding_sites = []
        num_domains = []
        domain_pos = []
        num_mutagens = []
        for i in range(len(variants)):
            if not variants[i]:
                num_variants.append(0)
            else:
                try:
                    variants[i].remove('')
                except Exception:
                    pass
                num_variants.append(len(variants[i]))
            if not dna_binds[i]:
                num_dna_binds.append(0)
            else:
                try:
                    dna_binds[i].remove('')
                except Exception:
                    pass
                num_dna_binds.append(len(dna_binds[i]))
            if not active_sites[i]:
                num_active_sites.append(0)
            else:
                try:
                    active_sites[i].remove('')
                except Exception:
                    pass
                num_active_sites.append(len(active_sites[i]))
            if not binding_sites[i]:
                num_binding_sites.append(0)
            else:
                try:
                    binding_sites[i].remove('')
                except Exception:
                    pass
                num_binding_sites.append(len(binding_sites[i]))
            if not domains[i]:
                num_domains.append(0)
                domain_pos.append([])
            else:
                try:
                    domains[i].remove('')
                except Exception:
                    pass
                all_pos = []
                for dom in domains[i]:
                    pos = dom.split('..')
                    all_pos.append((pos[0], pos[1].split(';')[0]))
                    pos1 = dom.split('..')[0]
                domain_pos.append(all_pos)
                num_domains.append(len(domains[i]))
            if not mutagens[i]:
                num_mutagens.append(0)
            else:
                try:
                    mutagens[i].remove('')
                except Exception:
                    pass
                num_mutagens.append(len(mutagens[i]))

        df['num_variants'] = num_variants
        df['num_isoforms'] = num_isoforms
        df['num_dna_binds'] = num_dna_binds
        df['num_active_sites'] = num_active_sites
        df['num_binding_sites'] = num_binding_sites
        df['num_domains'] = num_domains
        df['domain_positions'] = domain_pos
        df['num_mutagens'] = num_mutagens
        df['num_publications'] = num_publications
        self._logger.info("Parsed information added to data. Loading data into table")
        df.to_sql(table_name, pg_hook.get_sqlalchemy_engine(), schema=schema, if_exists='replace', index=False, chunksize=10000)
        #num_dna_binding = [0 if isinstance(text, float) else int(text.split(';/'))]
        self._logger.info("LOAD SUCCESSFUL")
    