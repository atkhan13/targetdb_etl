from include.extractManager.base_extracter import BaseExtracter
#from logging import Logger
import gzip
import pandas as pd
import urllib
import shutil
import boto3
from botocore import UNSIGNED
from botocore.config import Config
from include.utils.util import make_destination_foler
from pathlib import Path
from multiprocessing import Pool


class AwsExtract(BaseExtracter):
    """
    Extract method for resources that require download from AWS

    This class defines the extraction process for resources hosted within AWS.

    """
    def __init__(self, logger=None):
        """
        Initializes an AlphaFoldExtract instance

        Args
        -----
        logger: A logger instance for capturing logs. If not provided, 
        a default logger is created by the BaseExtracter.
        """

        super().__init__(logger)
    def extract(self, src, dst, data_name, prefix):
        """
        Performs extraction from AWS.

        Args
        ---
        src: str
            The source location to the dataset
        dst: Path
            The destination as to where the extracted file(s) will be stored
        data_name: str
            A label identifying the step being carried out. Used for loggin
        prefix: str
            String defining the prefix to add to the aws bucket path
        """
        print(prefix)
        self._logger.info(f"Starting extraction of {data_name}.")
        self._logger.info("Multiple file extraction from bucket requires directory specification.")
        make_destination_foler(dst)
        s3_client = boto3.client("s3", config=Config(signature_version=UNSIGNED))
        self._logger.info("Retrieving filenames from specified bucket")
        try:
            response = s3_client.list_objects_v2(Bucket=src, Prefix=prefix)
            files = response.get("Contents")
            self._logger.info(f"A total of {len(files)} to be downloaded. Beginning process now")

            i = 1
            for file in files:
                self._logger.info(f"Downloading file {file['Key']}")
                file_path = Path.joinpath(dst, file['Key'].replace('/', '_'))
                s3_client.download_file(
                    src,
                    file['Key'],
                    str(file_path)
                )
                self._logger.info(f"File successfully downloaded. {len(files) - i} files remaining")
                i += 1
        except Exception as e:
            self._logger.error(f"Unable to download file. Caught error: {e}")

        self._logger.info("EXTRACT SUCCESSFUL")