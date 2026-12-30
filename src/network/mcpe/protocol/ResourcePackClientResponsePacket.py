from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class ResourcePackClientResponsePacket(DataPacket):
    NETWORK_ID = ProtocolInfo.RESOURCE_PACK_CLIENT_RESPONSE_PACKET

    STATUS_REFUSED = 1
    STATUS_SEND_PACKS = 2
    STATUS_HAVE_ALL_PACKS = 3
    STATUS_COMPLETED = 4


    def __init__(self):
        super().__init__()
        self.status = 0
        self.pack_ids = []

    def decode(self):
        p = Packet(self._raw)
        self.status = p.get_ubyte()
        count = p.get_short()
        self.pack_ids = []
        for _ in range(count):
            self.pack_ids.append(p.get_string())

    def encode(self):
        p = Packet()
        p.put_ubyte(self.status)
        p.put_short(len(self.pack_ids))
        for pid in self.pack_ids:
            p.put_string(pid)
        self._raw = p.get_buffer()