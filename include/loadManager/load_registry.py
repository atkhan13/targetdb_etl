from pathlib import Path
import logging
import importlib

LOAD_DIR = Path('./include/loads')
LOAD_MOD_START = 'include.loads.'
class LoadRegistry:

    def __init__(self, logger=None):
        self.load_types = {}
        if logger is None:
            logger = logging.getLogger(__name__)
            logger.setLevel(logging.INFO)
        self._logger = logger
   
    @staticmethod
    def _filename_to_class(filename):
        return filename.replace('_', ' ').title().replace(' ', '')
   
    def register_loads(self):
        for load_path in LOAD_DIR.glob('[!{_}]*.py'):
            load_name = load_path.stem
            load_class_name = self._filename_to_class(load_name)
            self.load_types[load_name] = load_class_name
    def instantiate(self, load_name):
        module_name = LOAD_MOD_START + load_name
        try:
            load_class = self.load_types[load_name]
        except KeyError:
            raise KeyError(f"Invalid load type: {load_name} specified as load_type in config file for current step does not exist in loads directory")
        else:
            try:
                module = importlib.import_module(module_name)
                cls = getattr(module, load_class)
            except Exception as e:
                print(e)
                raise AttributeError(f"Cannot instantiate class {load_class} in module {load_name}. Please make sure class exists")
            else:
                instance = cls()
                return instance