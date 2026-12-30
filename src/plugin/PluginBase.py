from .Plugin import Plugin


class PluginBase(Plugin):
    def __init__(self, plugin_manager, server):
        self.plugin_manager = plugin_manager
        self.server = server
        self.logger = server.logger
        self.enabled = False

    def on_load(self):
        pass

    def on_enable(self):
        self.enabled = True

    def on_disable(self):
        self.enabled = False

    def get_name(self):
        return self.__class__.__name__

    def register_event(self, event_type, method_name):
        self.plugin_manager.event_bus.register(self, event_type, method_name)

    def register_command(self, command):
        self.server.command_manager.register(command)