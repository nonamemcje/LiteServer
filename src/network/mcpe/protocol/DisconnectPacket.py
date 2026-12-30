from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class DisconnectPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.DISCONNECT_PACKET

    REASON_UNKNOWN = 0
    REASON_CANNOT_CONNECT = 1
    REASON_SERVER_FULL = 2
    REASON_DISCONNECTED = 3
    REASON_KICKED = 4

    def __init__(self, reason=REASON_UNKNOWN, message=""):
        super().__init__()
        self.reason = reason
        self.message = message

    def encode(self):
        p = Packet()
        p.put_varint(self.reason)
        p.put_ubyte(1 if self.message else 0)
        if self.message:
            p.put_string(self.message)
        self._raw = p.get_buffer()

    def decode(self):
        p = Packet(self._raw)
        self.reason = p.get_varint()
        has_message = p.get_ubyte() == 1
        self.message = p.get_string() if has_message else ""