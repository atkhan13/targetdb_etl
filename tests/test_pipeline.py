import logging
import pytest
from pathlib import Path
from include.loadManager.base_loader import BaseLoader

def test_load_validate_with_existing_file(tmp_path):
    # Create a temporary file
    test_file = tmp_path / "testfile.txt"
    test_file.write_text("some data")

    loader = BaseLoader()
    assert loader.validate(str(test_file)) is True

def test_load_validate_with_existing_directory(tmp_path):
    # tmp_path is already an existing temporary directory
    loader = BaseLoader()
    assert loader.validate(str(tmp_path)) is True

def test_load_validate_with_nonexistent_path(tmp_path):
    # Create a path that does not exist
    nonexistent = tmp_path / "nonexistent"
    loader = BaseLoader()
    assert loader.validate(str(nonexistent)) is False
