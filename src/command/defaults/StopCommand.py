import os
import sys
from ..Command import Command


class StopCommand(Command):
    def __init__(self, server):
        super().__init__("stop", "Остановить сервер")
        self.server = server

    def execute(self, sender, args):
        sender.send_message("Stopping server...")
        self.server.stop()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(0)