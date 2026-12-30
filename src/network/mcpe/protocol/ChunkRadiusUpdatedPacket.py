from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class ChunkRadiusUpdatedPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.CHUNK_RADIUS_UPDATED_PACKET

    def __init__(self, radius=4):
        super().__init__()
        self.radius = radius

    def encode(self):
        p = Packet()
        p.put_varint(self.radius)
        self._raw = p.get_buffer()

    def decode(self):
        p = Packet(self._raw)
        self.radius = p.get_varint()