import glob
import importlib
import inspect
from pathlib import Path
from include.pluginManager.IPluginCore import IPluginCore
class IPluginManager():
    def __init__(self, plugin_dir):
        self.plugin_dir = plugin_dir
        self.plugin_registry = {}
    def collectPlugins(self):
        plugin_files = self.plugin_path.glob('*.py')
        for plugin_file in plugin_files:
            module_name = plugin_file.stem  # Get module name (filename without .py)
    
            # Dynamically import module
            spec = importlib.util.spec_from_file_location(module_name, str(plugin_file))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            # Find classes that inherit from IPluginCore
            for name, obj in inspect.getmembers(module, inspect.isclass):
                if issubclass(obj, IPluginCore) and obj is not IPluginCore:
                    plugin_instance = obj()  # Instantiate the plugin
                    self.plugin_registry[plugin_instance.__class__.__name__] = plugin_instance
                    #self.plugin_registry.append(plugin_instance)
    def collectPluginNames(self):
        plugin_files = self.plugin_path.glob('*.py')
        for plugin_file in plugin_files:
            module_name = plugin_file.stem  # Get module name (filename without .py)
    
            # Dynamically import module
            spec = importlib.util.spec_from_file_location(module_name, str(plugin_file))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            # Find classes that inherit from IPluginCore
            for name, obj in inspect.getmembers(module, inspect.isclass):
                if issubclass(obj, IPluginCore) and obj is not IPluginCore:
                    self.plugin_registry.append[obj().__class__.__name__]
    def getPlugin(self, mod, name):
        module_name = self.plugin_dir + '.' + mod
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as e:
            raise ModuleNotFoundError(f"The module {mod} does not exist or cannot be found in the specified directory. Please make sure module name is consistent with configuarion file module name")
        else:
            
            try:
                cls = getattr(module, name)
            except AttributeError as e:
                raise AttributeError(f"The attribute {name} in module {mod} does not exist. Please make sure the attribute has been instantiated or is named consistently with the configuration file plugin name")
            else:
                instance = cls()
                return instance
