from ..Command import Command


class StatusCommand(Command):
    def __init__(self, server):
        super().__init__("status", "Статус сервера")
        self.server = server

    def execute(self, sender, args):
        sessions = self.server.raknet.sessions
        players = [s for s in sessions.values() if s.get("state") == "HANDSHAKE_DONE"]
        sender.send_message(
            f"Status: {len(players)} players online, "
            f"TPS: {self.server.get_tps():.2f}, "
            f"Ticks: {self.server.tick_count}"
        )