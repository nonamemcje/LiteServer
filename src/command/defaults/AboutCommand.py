from ..Command import Command
from ...VersionInfo import NAME, VERSION


class AboutCommand(Command):
    def __init__(self, server):
        super().__init__("about", "Информация о ядре")
        self.server = server

    def execute(self, sender, args):
        sender.send_message(f"{NAME} v{VERSION} — Python server for Minecraft PE 1.1.x (PROTOCOL_VER=113)")