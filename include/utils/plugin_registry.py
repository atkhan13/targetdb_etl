from pathlib import Path
import logging
import importlib

LOAD_DIR = Path('./include/loads')
LOAD_MOD_START = 'include.loads.'
EXTRACT_DIR = Path('./include/extracts')
EXTRACT_MOD_START = 'include.extracts.'

class PluginRegistry:
    """
    Registry for managing Extract and Load plugins.
    - Scans the appropriate folder for available plugin files
    - Maps file names to class names
    - Imports and instantiates plugin class

    """

    def __init__(self, mode, logger=None):
        """
        Initializing the plugin registry.
        :param mode: Can be either 'extract' or 'load' to specify which plugin sets to register
        :param logger: Optional logger instance; if not provided, a default logger is created.
        """
        self.mode_types = {}
        self.mode = mode
        if logger is None:
            logger = logging.getLogger(__name__)
            logger.setLevel(logging.INFO)
        self._logger = logger
   
    @staticmethod
    def _filename_to_class(filename):
        """
        Convert a filename into a class name. 
        
        Example:
        -----
        'table_load' -> 'TableLoad'

        Note: all plugins in extracts and loads directory must follow this convention for naming classes for plugins to be registered and 
        instantiated correctly 
        """

        return filename.replace('_', ' ').title().replace(' ', '')
   
    def register(self):
        """
        Register all available plugins within the specified directory
        
        For each filename with a .py extention:
            - Convert the filename into a class name.
            - Store this as a mapping for later instantiation
        """
        if self.mode == 'extract':
            mode_path = EXTRACT_DIR
        else:
            mode_path = LOAD_DIR
        for path in mode_path.glob('[!{_}]*.py'):
            mode_name = path.stem
            mode_class_name = self._filename_to_class(mode_name)
            self.mode_types[mode_name] = mode_class_name
    def instantiate(self, mode_name):
        """
        Import and instantiate a plugin class

        Args
        -----
        mode_name: str
            The filename stem of a plugin (e.g., 'table_load' instead of 'table_load.py')
        
        Returns
        -----
        An instance of the plugin class

        Notes:
        In the config file the extract type MUST correspond to the filename stem of the plugin you want to use.
        
        Example:
        extraction method = table_load.py
        extract_type in config file = table_load
        """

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