from pathlib import Path
import logging
import importlib

LOAD_DIR = Path('./include/loads')
LOAD_MOD_START = 'include.loads.'
EXTRACT_DIR = Path('./include/extracts')
EXTRACT_MOD_START = 'include.extracts.'
class PluginRegistry:

    def __init__(self, mode, logger=None):
        self.mode_types = {}
        self.mode = mode
        if logger is None:
            logger = logging.getLogger(__name__)
            logger.setLevel(logging.INFO)
        self._logger = logger
   
    @staticmethod
    def _filename_to_class(filename):
        return filename.replace('_', ' ').title().replace(' ', '')
   
    def register(self):
        if self.mode == 'extract':
            mode_path = EXTRACT_DIR
        else:
            mode_path = LOAD_DIR
        for path in mode_path.glob('[!{_}]*.py'):
            mode_name = path.stem
            mode_class_name = self._filename_to_class(mode_name)
            self.mode_types[mode_name] = mode_class_name
    def instantiate(self, mode_name):
        if self.mode == 'extract':
            module_name = EXTRACT_MOD_START + mode_name
        else:
            module_name = LOAD_MOD_START + mode_name
        try:
            mode_class = self.mode_types[mode_name]
        except KeyError:
            raise KeyError(f"Invalid {mode} type: {mode_name} specified as {mode}_type in config file for current step does not exist in {mode}s directory")
        else:
            try:
                module = importlib.import_module(module_name)
                cls = getattr(module, mode_class)
            except Exception as e:
                raise AttributeError(f"Cannot instantiate class {mode_class} in module {mode_name}. Please make sure class exists and there are no errors in code. Caught exception: {e}")
            else:
                instance = cls()
                return instance