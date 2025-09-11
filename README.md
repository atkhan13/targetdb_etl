# TargetDB ELT Pipeline

Welcome to the ELT Pipeline for TargetDB! TargetDB is a tool to quickly query multiple publicly available databases and provide an integrated view of the information available about potential targets. This project executes the ELT pipeline for TargetDB which helps extract, load, and transform the publicly avaialable datasets that are leveraged by TargetDB. This project was generated using the Astronomer CLI, and relies on Apache Airflow to help schedule and monitor the workflow. This README describes the contents of the project, as well as how to run this project on your local machine.

## Table of Contents
- [ELT Pipeline Overview](#elt-pipeline-overview)
- [Installation](#installation)
- [Usage](#usage)
- [Project Contents](#project-contents)
- [Docker Compose File](#docker-compose-file)
- [Configuring ELT Steps](#configuring-elt-steps)
- [Transforming Data with DBT](#transforming-data-with-dbt)
- [Contributing](#contributing)
- [License](#license)

## ELT Pipeline Overview

<img width="2123" height="460" alt="ELT workflow" src="https://github.com/user-attachments/assets/bb9a99b6-604f-4a86-bcbf-829ea8d223b0" />

The ELT Pipeline Has the following general workflow:

(1) The configuration file is parsed. The configuration file is a yaml file which dictates what steps will be run in the ELT pipeline.

(2) The staging directory where all the raw extracted file are saved to is created if it does not already exist

(3) Each step in the configuration file is validated. This is to make sure the steps contain the necessary variables to correctly extract, load, and transform the data.

(4) Each resource specified in the configuration file steps is extracted and saved to the staging directory

(5) Each extracted resource specified in the configuration file steps is loaded to a PostgreSQL database

(6) The tables within the PostgreSQL database are transformed using DBT and saved as a new table. These transformations help link pieces of data together and format the data so that it is ready to be displayed in the TargetDB frontend

(7) The list_feature table is loaded to the Postgres database. This is a table which summarizes information from all the tables extracted, loaded, and transformed, within this pipeline and is used in the TargetDB frontend to help users compare targets against one another on different categories

(8) Scores for targets are calculared across seven different categories. Some of these categories will also have a quality score and these scores are loaded to the Postgres database

(9) The list_feature table is transformed using DBT to also included information from the scores tables.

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
## Usage

To run the ELT pipeline via CLI carry out the following commands:

(1) Build the project into a Docker image. This is used to build the Astro project and run it locally

```
astro dev start
```
By default, this will use the compose.yaml configuration file. In this project, the compose.yaml file is the original configuration file produced by Atronomer when initializing the project. To use your own configuration file (e.g., docker-compose.yaml) execute the following line:

```
astro dev start --compose-file docker-compose.yaml
```

For documentation on additional arguments with which you can run astro dev start with please refer to [this documentation](https://www.astronomer.io/docs/astro/cli/astro-dev-start)

(2) Run the etl_pipeline
```
astro run etl_pipeline
```
Please note that upon building this Astro project, you will be provided with details on how to monitor the Airflow dag via the web interface. Within this web interface you can observe running instances of your workflow and monitor and schedule processes. At this point in time, the ELT pipeline does not have a scheduled run, which means you will need to specify when to run the pipeline, which can be done either from the command line using the command in step (2), or from the web interface. For details on navigating the web interface please refer to [this documentation](https://airflow.apache.org/docs/apache-airflow/2.10.5/ui.html).


## Project Contents

This Astro project contains the following files and folders:

- dags: This folder contains the Python file for the ELT Airflow DAG.:
    - `example_astronauts`: This DAG shows a simple ETL pipeline example that queries the list of astronauts currently in space from the Open Notify API and prints a statement for each astronaut. The DAG uses the TaskFlow API to define tasks in Python, and dynamic task mapping to dynamically print a statement for each astronaut. For more on how this DAG works, see our [Getting started tutorial](https://www.astronomer.io/docs/learn/get-started-with-airflow). This is a default DAG generated by Astronomer.
    - `main`: The DAG which hosts the ELT pipeline tasks. This extracts steps from a config file and executes the extraction, loading, and transforming of these datasets onto a PostgreSQL database.
    - `dbtProject`: Folder which hosts the DBT project. This is what is used to transform the tables within the PostgreSQL database into the format which is then ready to be queries by an API and used in the TargetDB frontend. Please refer to the DBT section to understand how this is set up.
- Dockerfile: This file contains a versioned Astro Runtime Docker image that provides a differentiated Airflow experience which is given by default from Astronomer. It additionally contains commands to install fpocket which is used in the ETL Pipeline as well as commands to install the necessary packages to run dbt.
- include: This folder contains additional files that help execute the extract, and load process of the pipeline:
  - `extractManager`: Contains an abstract class which is inherited by all extract plugins
  - `extracts`: Contains all extract plugins which are used within the pipeline to extract resources and save the raw files to a staging directory
  - `loadManager`: Contains an abstract class which is inherited by all load plugins
  - `loads`: Contains all load plugins which are used within the pipeline to load resources found in the staging directory onto a PostgreSQL database.
  - `utils`: Contains additional scripts used within the pipeline:
    - `util`: Functions used throughout the pipeline. Currently contains a function to make a directory if it does not already exist which is used to help make directories in the extract step if the resource contains multiple files.
    - `plugin_registry`: A registry to manage all the extract and load plugins. Called in the main etl_pipeline dag, this helps instantiate the plugin specified in the configuration file and execute either the extract or load function from it.
    - `list_features`: Script to create the list_feature table in the TargetDB database. This is a table which summarizes all of the information within TargetDB. It must be run after the transform() task in the etl_pipeline as it relies on drawing information from transformed tables in the PostgreSQL database.
    - `target_score`: Script which scores a target. Target scoring occurs across 7 different categories, where some categories also include a quality score. This script calculates these scores and loads the data onto Postgres.
  - `config.yaml`: Configuration file which specifies what steps will be run in the ELT Pipeline. Please refer to the Configuring ETL Steps section to understand file set-up and requirements should you want to add additional resources.
- packages.txt: Defines OS-level packages needed for the project. It is provided by default and is currently empty.
- requirements.txt: Contains all Python packages needed to run the project along with versions used.
- dbt-requirements.txt: Specifies packaged needed to run dbt project.
- plugins: Allowd you to add custom or community plugins for the project. It is provided by default and is currently empty.
- airflow_settings.yaml: Use this local-only file to specify Airflow Connections, Variables, and Pools instead of entering them in the Airflow UI as you develop DAGs in this project. Here it is most important to input the connections section in order to define the connection to the Postgres database. 
- docker-compose.yaml: Edited Docker Compose file which helps control the entire application stack. This file was created by copying the default compose.yaml file created by the Astro project initialization. Details on the importance of this are highlighted below.

## Docker Compose File

This project uses a Docker Compose file to define and manage the multi-container environment required for running Apache Airflow and its dependencies. Docker Compose provides a simple way to:
- Define services: Specify each containerized service (e.g., Airflow scheduler, webserver).
- Configure networks: Allow services to communicate with each other through an isolated Docker network.
- Manage volumes: Persist important data such as logs, database state, and DAG files.
- Centralize configuration: Environment variables, ports, mounts, and other settings are declared in a single YAML file, making the deployment reproducible and easy to manage.

By default, when you initialize an Astro project, the Docker compose file is not visible in your directory. After you have run the command `astro dev start` to start a local Airflow environment, you can export the Docker Compose file used to start Airflow locally with the following command:

```
astro dev object export --compose
```
the `docker-compose.yaml` file provided in this repository is the product of exporting the Docker Compose file from initiating a local Airflow environment through the `astro dev start` and editing this file. This was done in order to define necessary mounts.

By default, any changes made in a Docker container are lost when the container stops. This means that, when extracting data and saving it within the container, once the container is stopped, those files will no longer exist upon a new restart of the container. To combat this, we take advantage of Docker's mechanisms for data persistence. 

Docker volumes are separate storages that exists outside of the container filesystem. They are then mounted into the container which allows Docker to interact with these filesystems but also maintains the persistence of these files if the container is stopped. Within the `docker-compose.yaml` file you will see under services, there are four container: postgres, scheduler, webserver, and triggerer. These services will also have a volumes section which adopts this general usage format:

```
<host_path>:<container_path>
```
Provided in the default Docker compose file are volume mounts to persist the filesystems within the repository, including dags, plugins, include, and so forth. We, however, additionally want to persist a filesystem which helps store the raw files that are extracted in the ELT pipeline. This is so that a User can have a record of the version of the data that was used to build the TargetDB database and is helpful for avoiding needing to re-reun the extract process during development. This means an additional volume mount needs to be added to these services. In the `docker-compose.yaml` file, it looks like this:

```
/data/staging_input:/usr/local/airflow/staging_input:z
```
This specifies the path in a local machine to a folder called `staging_input` where we want the extracted data to be saved. 

The default working directory for Airflow within the Docker container is

```
/usr/local/airflow/
```
And, so, we define a path in the container where we want to save the extracted files to, and since it is mounted to `/data/staging_input` in our local machine, we can persist these files to this path even when the container is stopped.

**Please Note**: The docker-compose.yaml file is 

## Configuring ELT Steps

Within the includes folder is a config.yaml file. This specifies what steps will be run within the ELT pipeline and contains the following general schema:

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
- **staging_dir**: Location where you want the raw files from the extract section to be saved to. Please note that when working with Astro Docker, the container has its own isolated file system which we then mount to a local machine. As mentioned, the default working directory is `/usr/local/airflow/`. In the provided `config.yaml` file, the staging_dir is: `/usr/local/airflow/staging_input/` as this is the directory in the container which we have mounted to the directory in the local machine where we want to save the extracted file to. It is important that you change this staging_dir accordingly to how you have mounted your volumes. Your filepath should always end with '/'. This is because of how the ELT pipeline parses filepaths.
- **step_name**: The name of the step you are executing. This is used to log what step is being executed during run of the pipeline.
- **extract_type**: Tells you which script in the extracts folder will be used to extract the data. It must be labeled the exact same way as the script in the extracts folder (excluding the .py extension). For example, if you want to download a file with a URL, there is the http_extract.py script within the extracts folder which executes this. In this case you would put http_extract as the extract_type in the config.yaml file.
- **source**: Defines the link or path to the resource that will be inputted into the extract method to get the data from. These can be links from FTP servers, aws buckets, or paths to folders if you have internal data.
- **load_type**: Tells you which script in the loads folder will be used to load the data to PostgreSQL database. Similar to extract_type, this must adopt the same name as the script you want to execute without the '.py' extension.
- **destination**: The raw data extracted will be saved to your staging_dir. Destination specifies name you want to save the raw data under. This might be a filename or a folder name depending on if you are extracting a single or multiple files respectively.
- **table_name**: Specieis which table in the PostgreSQL database you want to load the extracted data to
- **extract_var**: An optional value which may or may not be included for some steps which defines extra variables that might be passed to the extract scripts.
- **load_var**: An optional value which may or may not be included for some steps which defines extra variables that might be passed to the load scripts.

In most cases, extract_var and load_var are not needed. Some resources, however, need extra information to help with the process. For example, to load isoform expressiom data from GTEx, we also need the metadata of samples in the extracted data. This is because the raw data itself is too large to load everything, and so we only load data from samples that are taken from regions of interest. In this case we pass on the filepath to the metadata file in the load_var section. At the moment, there has only been a need to pass on a single extra variable to a load or extract script. If these requirements change, extra consideration needs to be taken to how to account for this.


Deploy Your Project Locally
===========================

1. Start Airflow on your local machine by running 'astro dev start'.

This command will spin up 4 Docker containers on your machine, each for a different Airflow component:

- Postgres: Airflow's Metadata Database
- Webserver: The Airflow component responsible for rendering the Airflow UI
- Scheduler: The Airflow component responsible for monitoring and triggering tasks
- Triggerer: The Airflow component responsible for triggering deferred tasks

2. Verify that all 4 Docker containers were created by running 'docker ps'.

Note: Running 'astro dev start' will start your project with the Airflow Webserver exposed at port 8080 and Postgres exposed at port 5432. If you already have either of those ports allocated, you can either [stop your existing Docker containers or change the port](https://www.astronomer.io/docs/astro/cli/troubleshoot-locally#ports-are-not-available-for-my-local-airflow-webserver).

3. Access the Airflow UI for your local Airflow project. To do so, go to http://localhost:8080/ and log in with 'admin' for both your Username and Password.

You should also be able to access your Postgres Database at 'localhost:5432/postgres'.

Deploy Your Project to Astronomer
=================================

If you have an Astronomer account, pushing code to a Deployment on Astronomer is simple. For deploying instructions, refer to Astronomer documentation: https://www.astronomer.io/docs/astro/deploy-code/

Contact
=======

The Astronomer CLI is maintained with love by the Astronomer team. To report a bug or suggest a change, reach out to our support.
