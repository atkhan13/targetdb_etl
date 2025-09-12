# TargetDB ELT Pipeline

Welcome to the ELT Pipeline for TargetDB! TargetDB is a tool to quickly query multiple publicly available databases and provide an integrated view of the information available about potential targets. This project executes the ELT pipeline which helps extract, load, and transform the publicly avaialable datasets that are leveraged by TargetDB. This project was generated using the Astronomer CLI, and relies on Apache Airflow to help schedule and monitor the workflow. This README describes the contents of the project, as well as how to run this project on your local machine.

## Table of Contents
- [ELT Pipeline Overview](#elt-pipeline-overview)
- [Installation](#installation)
- [Usage](#usage)
- [Project Contents](#project-contents)
- [Docker Compose File](#docker-compose-file)
- [Configuring ELT Steps](#configuring-elt-steps)
- [Adding a New Resource to the ELT Pipeline](#adding-a-new-resource-to-the-elt-pipeline)

## ELT Pipeline Overview

<img width="2123" height="460" alt="ELT workflow" src="https://github.com/user-attachments/assets/bb9a99b6-604f-4a86-bcbf-829ea8d223b0" />

The ELT Pipeline has the following general workflow:

1. The configuration file is parsed. The configuration file is a yaml file which dictates what steps will be run in the ELT pipeline. We can think of a step as a resource we want to extract, load, transform and display within the TargetDB tool. 
2. The staging directory where all the raw extracted files are saved to is created if it does not already exist
3. Each step in the configuration file is validated. This is to make sure the steps contain the necessary variables to correctly extract, load, and transform the data.
4. Each resource specified in the configuration file steps is extracted and saved to the staging directory
5. Each extracted resource specified in the configuration file steps is loaded to a PostgreSQL database
6. The tables within the PostgreSQL database are transformed using DBT and saved as a new table. These transformations help link pieces of data together, and formats the data so that it is ready to be displayed in the TargetDB frontend
7. The list_feature table is loaded to the Postgres database. This is a table which summarizes information from all the tables extracted, loaded, and transformed, within this pipeline, and is used in the TargetDB frontend to help users compare targets against one another on different categories
8. Scores for targets are calculared across seven different categories. Some of these categories will also have a quality score and these scores are loaded to the Postgres database
9. The list_feature table is transformed using DBT to also included information from the scores tables.

## Installation
(1) Install the Astronomer CLI

**For Linux**

Prerequisites:
- A container service like Podman or Docker Engine

```
curl -sSL install.astronomer.io | sudo bash -s
```
**For Windows (with winget)**

Prerequisites:
- Windows Subsystem for Linux (WSL) 2 enabled
```
winget install -e --id Astronomer.Astro
```
**For Mac**

Prerequisites:
- Homebrew
```
brew install astro
```

For a complete explanation of installation, including details on prerequisites, installing specific versions of Astronomer, and installing Astronomer on Windows manually, please refer to the [Astronomer Documentation](https://www.astronomer.io/docs/astro/cli/install-cli).

(2) Clone the repository
```
git clone https://github.com/atkhan13/targetdb_etl.git
```

(3) Navigate to your repo and add the dbt submodule
```
git submodule update --init --recursive
```
## Usage

To run the ELT pipeline via CLI carry out the following commands:

(1) Build the project into a Docker image. This is used to build the Astro project and run it locally

```
astro dev start
```
To use your own Docker Compose file, execute the following line:

```
astro dev start --compose-file your-docker-compose-file.yaml
```

For documentation on additional arguments with which you can run astro dev start with please refer to [this documentation](https://www.astronomer.io/docs/astro/cli/astro-dev-start)

(2) Run the etl_pipeline
```
astro run etl_pipeline
```
Please note that upon building this Astro project, you will be provided with details on how to monitor the Airflow dag via the web interface. Within this web interface you can observe running instances of your workflow, and monitor and schedule processes. At this point in time, the ELT pipeline does not have a scheduled run, which means you will need to specify when to run the pipeline, which can be done either from the command line using the command in step (2), or from the web interface. For details on navigating the web interface please refer to [this documentation](https://airflow.apache.org/docs/apache-airflow/2.10.5/ui.html).


## Project Contents

This Astro project contains the following files and folders:

- dags: This folder contains the Python file for the ELT Airflow DAG and the folder to he DBT project:
    - `example_astronauts`: This DAG shows a simple ETL pipeline example that queries the list of astronauts currently in space from the Open Notify API and prints a statement for each astronaut. The DAG uses the TaskFlow API to define tasks in Python, and dynamic task mapping to dynamically print a statement for each astronaut. For more on how this DAG works, see our [Getting started tutorial](https://www.astronomer.io/docs/learn/get-started-with-airflow). This is a default DAG generated by Astronomer.
    - `main`: The DAG which hosts the ELT pipeline tasks. This extracts steps from a config file and executes the extraction, loading, and transforming of these datasets onto a PostgreSQL database.
    - `dbtProject`: Folder which hosts the DBT project. This is what is used to transform the tables within the PostgreSQL database into the format which is then ready to be queried by an API and used in the TargetDB frontend. Please refer to the README within the `dbtProject` folder to understand how this is set up.
- Dockerfile: This file contains a versioned Astro Runtime Docker image that provides a differentiated Airflow experience which is given by default from Astronomer. It additionally contains commands to install fpocket which is used in the ELT Pipeline as well as commands to install the necessary packages to run dbt.
- include: This folder contains additional files that help execute the extract, and load processes of the pipeline:
  - `extractManager`: Contains an abstract class which is inherited by all extract plugins
  - `extracts`: Contains all extract plugins which are used within the pipeline to extract resources and save the raw files to a staging directory
  - `loadManager`: Contains an abstract class which is inherited by all load plugins
  - `loads`: Contains all load plugins which are used within the pipeline to load resources found in the staging directory onto a PostgreSQL database.
  - `utils`: Contains additional scripts used within the pipeline:
    - `util`: Functions used throughout the pipeline. Currently contains a function to make a directory if it does not already exist which is used to help make directories in the extract step if the resource contains multiple files.
    - `plugin_registry`: A registry to manage all the extract and load plugins. Called in the main elt_pipeline dag, this helps instantiate the plugin specified in the configuration file and execute either the extract or load function from it.
    - `list_features`: Script to create the list_feature table in the TargetDB database. This is a table which summarizes all of the information within TargetDB. It must be run after the transform() task in the elt_pipeline as it relies on drawing information from transformed tables in the PostgreSQL database.
    - `target_score`: Script which scores a target. Target scoring occurs across 7 different categories, where some categories also include a quality score. This script calculates these scores and loads the data onto Postgres.
  - `config.yaml`: Configuration file which specifies what steps will be run in the ELT Pipeline. Please refer to the 'Configuring ELT Steps' section to understand file set-up and requirements should you want to add additional resources.
- packages.txt: Defines OS-level packages needed for the project. It is provided by default and is currently empty.
- requirements.txt: Contains all Python packages needed to run the project along with versions used.
- dbt-requirements.txt: Specifies packaged needed to run dbt project.
- plugins: Allows you to add custom or community plugins for the project. It is provided by default and is currently empty.
- airflow_settings.yaml: Use this local-only file to specify Airflow Connections, Variables, and Pools instead of entering them in the Airflow UI as you develop DAGs in this project. Here it is most important to input the connections section in order to define the connection to your Postgres database. 

## Docker Compose File

This project uses a Docker Compose file to define and manage the multi-container environment required for running Apache Airflow and its dependencies. There are four containers which spin up when starting Airflow on your local machine, each for a different Airflow component:
- Postgres: Airflow's Metadata Database
- Webserver: The Airflow component responsible for rendering the Airflow UI
- Scheduler: The Airflow component responsible for monitoring and triggering tasks
- Triggerer: The Airflow component responsible for triggering deferred tasks

By default, when you initialize an Astronomer project, the Docker compose file is not visible in your directory. After you have run the command `astro dev start` to start a local Airflow environment, you can export the Docker Compose file used (normally called `compose.yaml`) to start Airflow locally with the following command:

```
astro dev object export --compose
```
Normally, any changes made in a Docker container are lost when the container stops. This means that, when extracting data and saving it within the container, once the container is stopped, those files will no longer exist upon a new restart of the container. To combat this, we take advantage of Docker's mechanisms for data persistence. 

In Docker containers, bind mounts allow you to link a directory on a host machine with a directory in the container. This means that changes in either location will then be reflected in both places. The default working directory for Airflow within the Docker container is

```
/usr/local/airflow/
```
In the `compose.yaml` file the following host directories are mounted into the Airflow container environment:

```
dags/ → /usr/local/airflow/dags

plugins/ → /usr/local/airflow/plugins

include/ → /usr/local/airflow/include

tests/ → /usr/local/airflow/tests
```
These are bind mounts that allow the project’s DAGs, plugins, helper scripts, and tests to be edited locally on the host machine while being immediately available to Airflow inside the container. This setup enables rapid development and testing, since code changes do not require rebuilding the Docker image. Within the `compose.yaml` file, under the volumes section for each service you will see this setup:

```
<host_path>:<container_path>
```
Which helps define the bind mount. You might want to additionally add a bind mount that ensures the staging directory on your local machine is shared with the Airflow container. This would look something like this:

```
<path_to_local_staging_input_directory>:/usr/local/airflow/staging_input
```

In this way, any files written to the `/usr/local/airflow/staging_input` are immediately visible on the host at the local path you have specified, and vice versa. This setup allows input data to persist even if the container is stopped or removed, since the files live on the host filesystem.


It is strongly recommended you export the Docker Compose file and add a bind mount for a staging input directory on your local machine where you want to store the extracted resources. This will allow you to keep track of the version of resources you have run the ELT pipeline on and also means you will not need to re-run the extract step for resources when going through the develpoment process. Adding this bind mount to the scheduler, webserver, and triggerer services.

## Configuring ELT Steps

Within the includes folder is a `config.yaml file`. This specifies what steps will be run within the ELT pipeline and contains the following general schema:

```
---
name: str
staging_dir: str
steps: 
    step_name:
        extract_type: str
        source: str
        load_type: str
        destination: str
        table_name: str
        extract_var: Optional(str)
        load_var: Optional(str)
```

- **name**: Name of the pipeline
- **staging_dir**: Location where you want the raw files from the extract section to be saved to. As mentioned in the previous section, when working with Astronomer Docker, the container has its own isolated file system which we then mount to a local machine. As mentioned, the default working directory is `/usr/local/airflow/`. In the provided `config.yaml` file, the staging_dir is: `/usr/local/airflow/staging_input/` as this is the directory in the container which we have mounted to the directory in the local machine where we want to save the extracted files to. It is important that you change this staging_dir accordingly to how you have defined your bind mounts. Your filepath in the staging_dir should always end with '/'. This is because of how the ELT pipeline parses filepaths.
- **step_name**: The name of the step you are executing. This is used to log what step is being executed during run of the pipeline.
- **extract_type**: Tells you which script in the extracts folder will be used to extract the data. It must be labeled the exact same way as the script in the extracts folder (excluding the .py extension). For example, if you want to download a file with a URL, there is the http_extract.py script within the extracts folder which executes this. In this case you would put http_extract as the extract_type in the `config.yaml` file.
- **source**: Defines the link or path to the resource that will be inputted into the extract method to get the data from. These can be links from FTP servers, aws buckets, or paths to folders if you have internal data.
- **load_type**: Tells you which script in the loads folder will be used to load the data to PostgreSQL database. Similar to extract_type, this must adopt the same name as the script you want to execute without the '.py' extension.
- **destination**: The raw data extracted will be saved to your staging_dir. Destination specifies the name you want to save the raw data under. This might be a filename or a folder name depending on if you are extracting a single or multiple files respectively.
- **table_name**: Specieis which table in the PostgreSQL database you want to load the extracted data to
- **extract_var**: An optional value which may be included for some steps which defines extra variables that might be passed to the extract scripts.
- **load_var**: An optional value which may be included for some steps which defines extra variables that might be passed to the load scripts.

In most cases, extract_var and load_var are not needed. Some resources, however, need extra information to help with the process. For example, to load isoform expressiom data from GTEx, we also need the metadata of samples in the extracted data. This is because the raw data itself is too large to load everything, and so we only load data from samples that are taken from regions of interest. In this case we pass on the filepath to the metadata file in the load_var section. At the moment, there has only been a need to pass on a single extra variable to a load or extract script. If these requirements change, extra consideration needs to be taken to how to account for this.

## Adding a New Resource to the ELT Pipeline

Should you wish to add a new resource to the pipeline, here is a general overview of the steps that must be conducted:

1. Determine where the source needs to be extracted from and how you are going to extract it
2. The extracts folder contains different methods for extracting. Some are specific to resources, and some are general, for example downloading from a URL, extracting multiple files from a directory, downloading a tar file and unzipping it, etc. If your extract method is new to the pipeline, add a script for it in the extracts folder. All extract scripts inherit the BaseExtracter class and have an extract method which is then called from the ELT DAG. Please refer to the `plugin_registry.py` file in the `util` folder for guidance on how to set up the extracts scripts so they are properly registered in the ELT DAG.
3. Do step 1 and 2 for how you want to load the data. All load scripts inherit the BaseLoader class and have a load method.
4. Add your resource to the `config.yaml` file and specify the extract_type, load_type, source, destination and table_name as well as any additional extract or load variables you need.
5. in the `dbtProject` folder within the `dags` folder, navigate to the `models` folder and add a .sql script for transforming the data in your new table. Refer to the README in `dbtProject` to understand how these DBT transformations are set up.
6. In `list_feature.py` add a function to get data from your transformed table and merge it to the list_feature table.
7. If you want this data to contribute to the scores for any category edit the `target_scores.py` function.
8. Run the ELT pipeline with the new step in your `config.yaml` file!
