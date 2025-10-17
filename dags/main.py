from pathlib import Path
from airflow import DAG
from airflow.decorators import task, dag
import yaml
import logging
from schema import Schema, SchemaError, Optional
from pendulum import datetime
import os
import sys
from include.utils.list_features import ListFeatures
from include.utils.target_score import TargetScores
from include.utils.plugin_registry import PluginRegistry
from airflow.hooks.postgres_hook import PostgresHook
from airflow.models import Variable
from airflow.settings import Session
from airflow.models import Connection
from cosmos import DbtTaskGroup, ProfileConfig, ProjectConfig, ExecutionConfig, RenderConfig
from cosmos.profiles import PostgresUserPasswordProfileMapping
from urllib.request import urlretrieve
from dotenv import load_dotenv
import pandas as pd
#To access environment variables
load_dotenv()

def header_included(step_name):
    """
    Determine whether a given resource expects a header row in its input file.

    Certain resources (e.g. some MGI or Reactome files) do not include headers, and therefore the first row 
    should not be treated as a header during loading.

    Args
    -----
    step_name: str
        The name of the step, as specified in the 'config.yaml' file
    
    Returns
    -----
    True if resource is expected to contain a header row, False otherwise

    Notes:
    Developers can extend the `header_not_inc_list` to account for additional resources that do not provide headers.

    """

    header_not_inc_list = ['mgi_mapping', 'mgi_phenotype', 'mgi_genotype', 'reactome pathway', 'reactome reaction',
    'reactome pathway list', 'reactome pathway hierarchies']
    if step_name in header_not_inc_list:
        return False
    return True

#Defines profile used to run DBT Project folder for SQL transformations
profile_config = ProfileConfig( 
    profile_name="default", 
    target_name="dev", 
    profile_mapping=PostgresUserPasswordProfileMapping( 
        conn_id="targetdb", 
        profile_args={"schema": "targetdb"}, 
    ), 
)

@dag(
    dag_id = "elt_pipeline",
    default_args={"owner": "airflow", "retries": 1},
    description = "A pipeline to extract, process, and save publicly available data for the TargetDB platform",
    schedule=None,
    catchup=False,
    start_date=datetime(2025, 3, 3)
)
def elt_pipeline():
    """
    Main DAG which specifies each task as well the depenedencies of tasks on one another
    """

    #logger
    logger = logging.getLogger(__name__)

    @task()
    def log_start():
        """
        Initiates logger to tell User Pipeline has begun
        """
        
        logger.info('Beginning ETL pipeline')

    @task()
    def init_config():
        """
        Reads configuration file so that data from it can be accessed

        Returns
        -----
        Dict of steps parsed from config file

        Notes
        -----
        - Assumes config files is in includes directory. Change accordingly if needed
        """

        logger.info('Initializing configuration file')
        logger.debug('Loading yaml file')
        
        try:
            config_file = Path('./include/config.yaml') #Change path if necessary
            yaml_file = Path.read_text(config_file)
            return yaml.safe_load(yaml_file) or {}
        except Exception as e:
            logger.critical(f'Error parsing config file: {e}')
            sys.exit(1)
    
    @task
    def validate_steps(yaml_dict):
        """
        Validates each step in config file. 
        
        Schema below defines what information each step in config file should provide. 
        This includes:
        - extract_type: Tells you which function in the extracts folder will be used to extract the data
        - source: Defines the link to the resource that will be inputted in the extract function to get the data from
        - load_type: Tells you which function in the loads folder will be used to load the data to PostgreSQL database 
        - destination: The raw data extracred will be saved to local machine. Destination specifies name you want to save the raw data under
        - table_name: Specieis which table in the PostgreSQL database you want to load the extracted data to
        - extract_var: Extra variables that are passed to extract functions
        - load_var: Extra variables that are passed to load function
        
        If any step violates this schema and error will be thrown

        Notes
        -----
        - At the moment, pipeline assumes only one extra variables passed onto load and extract functions. Should the requirements
        for this change, it might be best to separate variables by a separator and parse for these in the extract and load functions
        
        """

        logger.info("Validating configuration file schema")
        config_schema = Schema({
            "name": str,
            "staging_dir": str,
            "schema": str,
            "steps": {
                Optional(str): {
                    "extract_type": str,
                    "source": str,
                    "load_type": str,
                    "destination": str,
                    "table_name": str,
                    Optional("extract_var"): str,
                    Optional("load_var"): str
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
    def make_dir_if_not_exist(yaml_dict):
        """
        Makes the staging directory where extract function saves raw files to if it does not exist

        In the Config file, we specify the location of the straging directory within the Docker Container. This
        will always have the initial path of /usr/local/airflow/. This function checks that the staging directory exists
        and if not, creates it. The staging direcotry is where the raw files extracted will be saved to
        """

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
    def extract(yaml_dict):
        """
        Function to extract resources for each step in the confid file

        Args
        -----
        yaml_dict: Dictionary
            Parsed steps from config file
        
        This first creates a registry of all plugins in the extracts directory. Then, for each step,
        we get the extract_type defined in the config file. Once the appropriate extract script has been 
        instantiated, we then call the extract method within that script

        Raises
        -----
        Exception if error occurs when instantiating plugin. Type of error depends on what was raised from instantiation attempt

        Notes
        -----
        - The extract_type in the config file must have the same name as the script in the extracts folder.
        Example:
         http_extract in config.yaml calls http_extract.py in extract folder
        - This is very important as a imperfect match will result in an error.
        """

        logger.info('Beggining extraction of data sources')
        logger.info("Registering all extract types in extracts directory")
        registry = PluginRegistry(mode='extract')
        registry.register()
        steps = yaml_dict.get('steps')

        for key, value in steps.items():
            extract_name = value['extract_type']
            #If using a database that has already been extracted in a previous step set extract_name to no_extract to avoid 
            #re-doing the process
            if extract_name == 'no_extract':
                continue

            dst = Path(yaml_dict.get('staging_dir') + value['destination'])
            try:
                extracter = registry.instantiate(extract_name)
            except Exception as e:
                logger.error("Issue loading plugin")
                logger.error(f'Error for step {key}: {e}')
                sys.exit(1)
            else:
                if "extract_var" in value:
                    extracter.extract(value['source'], dst, key, value["extract_var"])
                else:
                    extracter.extract(value['source'], dst, key)
            
    
    @task
    def load(yaml_dict):
        """
        Method to load extracting resources onto PostgreSQL database

        Args
        -----
        yaml_dict: Dictionary
            Parsed steps from config file
        
        Raises
        -----
        Exception if error occurs when instantiating plugin. Type of error depends on what was raised from instantiation attempt

        Similar to the extract step, the load step first creates a registry of all plugins in the loads directory, and instantiates
        the correct load plugin for each step. Before calling the load function within the plugin, here we first validate that the extraction
        step previously called resulted in a file being saved to the staging directory which can then be passed in the load function. If
        the validation was not successful, this step automatically moves on to the next step.  
        """
        
        logger.info('Beggining load of data into databse')
        logger.info("Registering all load types in loads directory")
        registry = PluginRegistry(mode='load')
        registry.register()
        steps = yaml_dict.get('steps')
        pg_hook = PostgresHook(postgres_conn_id='targetdb')
        logger.info("Connection to database established")

        for key, value in steps.items():
            load_name = value['load_type']
            #If you need to extract a function but don't want to load it (e.g., isoform metadata is extracted but not loaded,
            #rather used in isoform_load to help load specific meatadata) then set load_type to no_laod in config file to avoid
            #loading step
            if value['load_type'] == 'no_load':
                continue
            
            dst = Path(yaml_dict.get('staging_dir') + value['destination'])#
            schema = yaml_dict.get('schema')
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
                    logger.info(f"Extraction was successfully validated!")
                    if(header_included(key)):
                        if "load_var" in value:
                            loader.load(dst, pg_hook, schema, key, value['table_name'], value['load_var'])
                        else:
                            loader.load(dst, pg_hook, schema, key, value['table_name'])
                    else:
                        if "load_var" in value:
                            loader.load(dst, pg_hook, schema, key, value['table_name'], value['load_var'], header=None)
                        else:
                            loader.load(dst, pg_hook, schema, key, value['table_name'], header=None)
                else:
                    logger.info(f"Validation of extraction for {key} was unsuccessful...Moving onto next step")
                    continue
    
    def transform():
        """
        Method to call DBT models in dbtProject folder to transform tables

        Each .sql file in models folder is a table generated via sql statements. Here we exclude
        the list_feature table as this is produced after we transform the data (as it relies on these transformed tables)

        Returns
        -----
        DbTaskGroup
            An Airflow task group containing dbt tasks for all models in the 
            project (except those explicitly excluded). This task group can 
            be added to a DAG to execute the dbt transformations.
        """
        return DbtTaskGroup(
            group_id = 'dbt_transformation',
            project_config=ProjectConfig(os.getenv("DBT_PROJECT_PATH")),
            profile_config=profile_config,
            execution_config=ExecutionConfig(dbt_executable_path='dbt'),
            render_config=RenderConfig(
                exclude=["list_feature"],
            ),
            operator_args={"install_deps": True},
            default_args={"retries": 2},
        )
    
    @task()
    def list_features():
        """
        Generates the list_feature table 
        
        The list_feature table contains a list of properties for targets based
        on information extracted, loaded, and transformed in this pipeline. This calls the ListFeatures
        class which summarizes information from tables and merges them into a single table loaded onto Postgres

        """
        featureMaker = ListFeatures(pg_hook=PostgresHook(postgres_conn_id='targetdb'))
        featureMaker.get_features()

    @task()
    def score_targets():
        """
        Generates scoring tables inputted into PostgreSQL database

        This function calls the TargetScores class which calculates scores for targets based on information
        extracted, loaded, and transformed in this pipeline. The information is then loaded onto PostgreSQL database
        """

        scorer = TargetScores(pg_hook=PostgresHook(postgres_conn_id='targetdb'))
        scorer.get_scores()
    
    
    def transform_list_features():
        """
        Transforms list_feature table by calling dbt model

        Here we only select the list_feature table to avoid rerunning the previously transformed tables

        Returns
        -----
        DbTaskGroup
            An Airflow task group containing dbt tasks for all models in the 
            project (except those explicitly excluded). This task group can 
            be added to a DAG to execute the dbt transformations.
        """

        return DbtTaskGroup(
            group_id = 'list_feature_transformation',
            project_config=ProjectConfig(os.getenv("DBT_PROJECT_PATH")),
            profile_config=profile_config,
            execution_config=ExecutionConfig(dbt_executable_path='dbt'),
            render_config=RenderConfig(
                select=["list_feature"],
            ),
            operator_args={"install_deps": True},
            default_args={"retries": 2},
        )
    @task
    def check_path():
        pg_hook = PostgresHook(postgres_conn_id='targetdb')
        connection = pg_hook.get_conn()
        cursor = connection.cursor()
        cursor.execute(
            "SHOW search_path;"
        )
        print(pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description]))
    #Specifies dependencies of tasks on one another    
    log_start()
    config_file = init_config()
    make_dir_if_not_exist(config_file) >> validate_steps(config_file) >> list_features()
    logger.info("ELT PIPELINE COMPLETE")

#Calls elt_pipeline
elt_pipeline()