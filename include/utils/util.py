import logging
import os

logger = logging.getLogger(__name__)

def make_destination_foler(dst):
    """
    Function to make folder if it does not already exist

    Args
    -----
    dst: str
        Path to folder to create if it does not already exist
    """
    logger.info(f"Checking if specified directory exists")
    does_exist = os.path.exists(dst)
    if does_exist:
        logger.info("Directory exists")
    else:
        logger.info("Directory does not exist, creating now")
        os.makedirs(dst)
        logger.info("Directory has been created")