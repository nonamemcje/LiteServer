import time
from ..Command import Command


class TpsCommand(Command):
    def __init__(self, server):
        super().__init__("tps", "Показать TPS сервера")
        self.server = server

    def execute(self, sender, args):
        tps = self.server.get_tps()
        sender.send_message(f"TPS: {tps:.2f} (target 20.00)")