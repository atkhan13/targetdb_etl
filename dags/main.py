from pathlib import Path
from airflow import DAG
from airflow.decorators import task, dag
import yaml
import logging
from schema import Schema, SchemaError, Optional
from pendulum import datetime
import os
import sys
from include.pluginManager.pluginManager import IPluginManager
from include.utils.list_features import ListFeatures
from include.utils.target_score import TargetScores
from include.loadManager.load_registry import LoadRegistry
from include.utils.plugin_registry import PluginRegistry
from airflow.hooks.postgres_hook import PostgresHook
from airflow.models import Variable
from airflow.settings import Session
from airflow.models import Connection
from cosmos import DbtTaskGroup
from urllib.request import urlretrieve

def header_included(step_name):
    header_not_inc_list = ['mgi_mapping', 'mgi_phenotype', 'mgi_genotype', 'reactome pathway', 'reactome reaction',
    'reactome pathway list', 'reactome pathway hierarchies']
    if step_name in header_not_inc_list:
        return False
    return True

@dag(
    dag_id = "etl_pipeline",
    default_args={"owner": "airflow", "retries": 1},
    description = "A pipeline to extract, process, and save publicly available data for the TargetDB platform",
    schedule=None,
    catchup=False,
    start_date=datetime(2025, 3, 3)
)
def etl_pipeline():
    logger = logging.getLogger(__name__)
    @task()
    def log_start():
        logger.info('Beginning ETL pipeline')

    @task()
    def load_plugins():
        logger.info('Loading all available plugins')
        manager = IPluginManager("./plugins")
        manager.collectPlugins()
        plugins = manager.getPlugins()
        return plugins

    @task()
    def init_config():
        logger.info('Initializing configuration file')
        logger.debug('Loading yaml file')
        
        try:
            config_file = Path('./include/config.yaml')
            yaml_file = Path.read_text(config_file)
            return yaml.safe_load(yaml_file) or {}
        except Exception as e:
            logger.critical(f'Error parsing config file: {e}')
            sys.exit(1)
    
    @task()
    def get_steps(yaml_dict):
        logger.info('Extracting steps to execute in ETL pipeline')
        print(yaml_dict)
        steps = yaml_dict.get('steps', {})
        if not steps:
            logger.error('No steps given to execute, exiting system')
            sys.exit(1)
        else:
            return steps
    
    @task
    def validate_steps(yaml_dict):
        logger.info("Validating configuration file schema")
        config_schema = Schema({
            "name": str,
            "staging_dir": str,
            "steps": {
                Optional(str): {
                    "extract_type": str,
                    "source": str,
                    "load_type": str,
                    "destination": str,
                    "table_name": str,
                },
            }
        })
        try:
            config_schema.validate(yaml_dict)
            logger.info("Configuration is valid.")
        except SchemaError as se:
            logger.error("Configuration file is missing elements")
            raise se
    
    @task
    def register_loads():
        logger.info("Registering all load types in loads directory")
        registry = LoadRegistry()
        registry.register_loads()
        registry.instantiate('table_loader')

    
    
    @task
    def make_dir_if_not_exist(yaml_dict):
        logger.info("Checking if staging directory exists")
        path = yaml_dict.get('staging_dir')
        does_exist = os.path.exists(path)
        if does_exist:
            logger.info("Staging directory exists")
        else:
            logger.info("Staging directory does not exist, creating now")
            os.makedirs(path)
            logger.info("Staging directory has been created")
    
    @task
    def check_dir(yaml_dict) -> None:
        """Check working conditions for a path.

        The function will make sure that the directory exists and is writable. If it
        does not exist, the function will attempt to create it.

        :param path: The path to check. Must be a directory.
        :type path: Path
        :raises SystemExit: If the directory is not writable.
        :raises SystemExit: If there is an error creating the directory.
        :return: `None` if all checks pass.
        :rtype: None
        """
        path = Path(yaml_dict.get('staging_dir'))
        print(path)
        if path.is_file():
            logger.critical('path exists and is a file, expected a directory')
            sys.exit(1)
        logger.info(f'checking directory {path}')

        if path.is_dir():
            logger.info('directory exists')
            if not os.access(path, os.W_OK):
                logger.critical('directory is not writtable')
                sys.exit(1)
            logger.info('directory is writtable')
        else:
            logger.info('directory does not exist, creating it')
            try:
                Path(path).mkdir(parents=True, exist_ok=True)
            except OSError as e:
                logger.critical(f'error creating dir: {e}')
                sys.exit(1)
        logger.info('directory checks passed')
    
    @task()
    def run_etl(yaml_dict):
        logger.info("Running ETL pipeline")
        manager = IPluginManager("plugins")
        steps = yaml_dict.get('steps')
        pg_hook = PostgresHook(postgres_conn_id='targetdb')
        logger.info("Connection to database established")

        logger.info("Loading and executing plugins for each step")
        for key, value in steps.items():
            module_name = value['plugin']['module']
            class_name = value['plugin']['name']
            dst = Path(yaml_dict.get('staging_dir') + value['destination'])
            #dst =  Path('input/staging_input/' + value['destination'])
            try:
                plugin = manager.getPlugin(module_name, class_name)
            except Exception as e:
                logger.error("Issue loading plugin")
                logger.error(f'Error for step {key}: {e}')
                sys.exit(1)
            else:
                #plugin.extract(value['extract_type'], value['source'], dst)
                plugin.load(dst, pg_hook)
    
    @task
    def extract(yaml_dict):
        logger.info('Beggining extraction of data sources')
        logger.info("Registering all extract types in extracts directory")
        registry = PluginRegistry(mode='extract')
        registry.register()
        steps = yaml_dict.get('steps')

        for key, value in steps.items():
            extract_name = value['extract_type']

            dst = Path(yaml_dict.get('staging_dir') + value['destination'])
            try:
                extracter = registry.instantiate(extract_name)
            except Exception as e:
                logger.error("Issue loading plugin")
                logger.error(f'Error for step {key}: {e}')
                sys.exit(1)
            else:
                extracter.extract(value['source'], dst, key)
            
    
    @task
    def load(yaml_dict):
        logger.info('Beggining load of data into databse')
        logger.info("Registering all load types in loads directory")
        registry = PluginRegistry(mode='load')
        registry.register()
        steps = yaml_dict.get('steps')
        pg_hook = PostgresHook(postgres_conn_id='targetdb')
        logger.info("Connection to database established")

        for key, value in steps.items():
            load_name = value['load_type']
            if value['extract_type'] == 'internal_extract':
                dst = Path(value['destination'])
            else:
                dst = Path(yaml_dict.get('staging_dir') + value['destination'])#
            #dst =  Path('input/staging_input/' + value['destination'])
            try:
                loader = registry.instantiate(load_name)
            except Exception as e:
                logger.error("Issue loading plugin")
                logger.error(f'Error for step {key}: {e}')
                sys.exit(1)
            else:
                #plugin.extract(value['extract_type'], value['source'], dst)#
                logger.info(f"Validating extraction was saved to staging directory for {key}")
                validate = loader.validate(dst)
                if validate:
                    if(header_included(key)):
                        loader.load(dst, pg_hook, key, value['table_name'])
                    else:
                        loader.load(dst, pg_hook, key, value['table_name'], header=None)
                else:
                    continue
    @task()
    def list_features():
        featureMaker = ListFeatures(pg_hook=PostgresHook(postgres_conn_id='targetdb'))
        featureMaker.get_features()

    @task()
    def score_targets():
        scorer = TargetScores(pg_hook=PostgresHook(postgres_conn_id='targetdb'))
        scorer.get_scores()

    @task()
    def create_postgres_connection():
        conn = Connection(
            conn_id="postgres",
            conn_type="postgres",
            host="localhost",
            schema="airflow_db",
            login="postgres",
            password="postgres",
            port=5432,
        )
        
        session = Session()
        if not session.query(Connection).filter(Connection.conn_id == "my_postgres").first():
            session.add(conn)
            session.commit()
        session.close()
    @task 
    def test():
        pg_hook = PostgresHook(postgres_conn_id='targetdb')
        connection = pg_hook.get_conn()
        cursor = connection.cursor()
        cursor.execute(
        "CREATE TABLE IF NOT EXISTS books_table (title VARCHAR, author VARCHAR, publish_date INT)"
        )
        cursor.execute(
            "INSERT INTO books_table (title, author, publish_date) VALUES (%s, %s, %s)",
            ['Test', 'dr.test', '01082020']
        )
        connection.commit()
        cursor.close()
        connection.close()
    @task
    def check():
        print(os.path.isfile(Path('/usr/local/airflow/staging_input/ensembl_xref.txt.gz')))
        urlretrieve('https://files.rcsb.org/view/1fkn.pdb', '/usr/local/airflow/staging_input/staging_input/1fkn.pdb')
    
    log_start()
    config_file = init_config()
    #[check_dir(config_file), validate_steps(config_file)] >> run_etl(config_file) >> check()
    #run_etl(config_file) >> check()
    # check() >> validate_steps(config_file) >> run_etl(config_file)
    #validate_steps(config_file) >> load(config_file)
    make_dir_if_not_exist(config_file) >> validate_steps(config_file) >> load(config_file)
    #check()

etl_pipeline()