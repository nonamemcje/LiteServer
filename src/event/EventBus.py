class EventBus:
    def __init__(self, server=None):
        self.server = server
        self._listeners = {}  # event_type -> list of (plugin, method_name)

    def register(self, plugin, event_type, method_name):
        self._listeners.setdefault(event_type, []).append((plugin, method_name))

    def unregister_plugin(self, plugin):
        for event_type in list(self._listeners.keys()):
            self._listeners[event_type] = [
                (p, m) for (p, m) in self._listeners[event_type] if p is not plugin
            ]

    def call(self, event):
        if self.server is not None:
            return self.server.load_monitor.measure("plugin_events", self._call_inner, event)
        return self._call_inner(event)

    def _call_inner(self, event):
        for plugin, method_name in self._listeners.get(type(event), []):
            method = getattr(plugin, method_name, None)
            if method:
                method(event)