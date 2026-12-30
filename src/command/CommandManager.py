from .Command import Command


class CommandManager:
    def __init__(self, server):
        self.server = server
        self.commands = {}

    def register(self, command):
        self.commands[command.name] = command

    def dispatch(self, sender, message):
        return self.server.load_monitor.measure(
            "command_dispatch", self._dispatch_inner, sender, message
        )

    def _dispatch_inner(self, sender, message):
        if not message.startswith("/"):
            return False
        parts = message[1:].split()
        if not parts:
            return False
        name = parts[0].lower()
        args = parts[1:]
        cmd = self.commands.get(name)
        if cmd is None:
            sender.send_message(f"Unknown command: {name}")
            return True
        cmd.execute(sender, args)
        return True

    def list_commands(self):
        return sorted(self.commands.keys())