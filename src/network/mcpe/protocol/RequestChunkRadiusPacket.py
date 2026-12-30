from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class RequestChunkRadiusPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.REQUEST_CHUNK_RADIUS_PACKET

    def __init__(self):
        super().__init__()
        self.radius = 4

    def decode(self):
        p = Packet(self._raw)
        self.radius = p.get_varint()

    def encode(self):
        p = Packet()
        p.put_varint(self.radius)
        self._raw = p.get_buffer()