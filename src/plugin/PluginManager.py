import os
import importlib.util
from .PluginBase import PluginBase


class PluginManager:
    def __init__(self, server, plugins_dir="plugins"):
        self.server = server
        self.plugins_dir = plugins_dir
        self.plugins = {}
        self.event_bus = server.event_bus
        os.makedirs(plugins_dir, exist_ok=True)

    def load_all(self):
        for filename in os.listdir(self.plugins_dir):
            if not filename.endswith(".py"):
                continue
            path = os.path.join(self.plugins_dir, filename)
            self.load_plugin(path)

    def load_plugin(self, path):
        name = os.path.splitext(os.path.basename(path))[0]
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        plugin_class = getattr(module, "PluginClass", None)
        if plugin_class is None:
            self.server.logger.warning(f"Plugin {name} has no PluginClass")
            return
        plugin = plugin_class(self, self.server)
        self.plugins[plugin.get_name()] = plugin
        plugin.on_load()
        plugin.on_enable()
        self.server.logger.info(f"Loaded plugin: {plugin.get_name()}")

    def disable_all(self):
        for plugin in self.plugins.values():
            plugin.on_disable()
            self.event_bus.unregister_plugin(plugin)
        self.plugins.clear()