class PlayerSender:
    def __init__(self, server, addr):
        self.server = server
        self.addr = addr

    def send_message(self, message):
        from ..network.mcpe.protocol.TextPacket import TextPacket
        from ..network.raklib.RakNetInterface import RakNetInterface
        pkt = TextPacket()
        pkt.type = TextPacket.TYPE_RAW
        pkt.message = message
        pkt.encode()
        raknet = self.server.raknet
        raknet._send_batch(self.addr, [(pkt.pid(), pkt._raw)])