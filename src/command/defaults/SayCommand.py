from ..Command import Command


class SayCommand(Command):
    def __init__(self, server):
        super().__init__("say", "Отправить сообщение всем")
        self.server = server

    def execute(self, sender, args):
        from ...network.mcpe.protocol.TextPacket import TextPacket
        text = " ".join(args)
        if not text:
            sender.send_message("Usage: /say <message>")
            return
        pkt = TextPacket()
        pkt.type = TextPacket.TYPE_RAW
        pkt.message = f"[Server] {text}"
        pkt.encode()
        for addr, sess in self.server.raknet.sessions.items():
            if sess.get("state") != "HANDSHAKE_DONE":
                continue
            self.server.raknet._send_batch(addr, [(pkt.pid(), pkt._raw)])
        sender.send_message(f"Broadcast: {text}")