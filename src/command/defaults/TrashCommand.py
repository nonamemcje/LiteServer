from ..Command import Command


class TrashCommand(Command):
    def __init__(self, server):
        super().__init__("trash", "Показать нагружающие процессы")
        self.server = server

    def execute(self, sender, args):
        for line in self.server.load_monitor.get_report():
            sender.send_message(line)