from ..Command import Command


class ListCommand(Command):
    def __init__(self, server):
        super().__init__("list", "Список игроков")
        self.server = server

    def execute(self, sender, args):
        sessions = self.server.raknet.sessions
        names = [s.get("username", "?") for s in sessions.values() if s.get("state") == "HANDSHAKE_DONE"]
        sender.send_message(f"Players ({len(names)}): {', '.join(names) if names else 'none'}")