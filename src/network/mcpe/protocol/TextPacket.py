from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo

class TextPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.TEXT_PACKET

    TYPE_RAW = 0
    TYPE_CHAT = 1
    TYPE_TRANSLATION = 2
    TYPE_POPUP = 3
    TYPE_TIP = 4
    TYPE_SYSTEM = 5
    TYPE_WHISPER = 6
    TYPE_ANNOUNCEMENT = 7

    def __init__(self):
        super().__init__()
        self.type = self.TYPE_RAW
        self.source = ""
        self.message = ""
        self.parameters = []

    def decode(self):
        p = Packet(self._raw)
        self.type = p.get_ubyte()
        if self.type in (self.TYPE_CHAT, self.TYPE_WHISPER, self.TYPE_ANNOUNCEMENT):
            self.source = p.get_string()
            self.message = p.get_string()
        elif self.type in (self.TYPE_RAW, self.TYPE_TIP, self.TYPE_SYSTEM):
            self.message = p.get_string()
        elif self.type in (self.TYPE_TRANSLATION, self.TYPE_POPUP):
            self.message = p.get_string()
            count = p.get_unsigned_varint()
            self.parameters = [p.get_string() for _ in range(count)]

    def encode(self):
        p = Packet()
        p.put_ubyte(self.type)
        if self.type in (self.TYPE_CHAT, self.TYPE_WHISPER, self.TYPE_ANNOUNCEMENT):
            p.put_string(self.source)
            p.put_string(self.message)
        elif self.type in (self.TYPE_RAW, self.TYPE_TIP, self.TYPE_SYSTEM):
            p.put_string(self.message)
        elif self.type in (self.TYPE_TRANSLATION, self.TYPE_POPUP):
            p.put_string(self.message)
            p.put_unsigned_varint(len(self.parameters))
            for param in self.parameters:
                p.put_string(param)
        self._raw = p.get_buffer()
