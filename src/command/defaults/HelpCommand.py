from ..Command import Command


class HelpCommand(Command):
    def __init__(self, server):
        super().__init__("help", "Список команд")
        self.server = server

    def execute(self, sender, args):
        cmds = self.server.command_manager.list_commands()
        sender.send_message("Commands: " + ", ".join("/" + c for c in cmds))