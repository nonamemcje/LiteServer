from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo
from ....math.Vector3 import Vector3

class RemoveBlockPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.REMOVE_BLOCK_PACKET

    def __init__(self):
        super().__init__()
        self.position = Vector3(0, 0, 0)

    def decode(self):
        p = Packet(self._raw)
        x = p.get_varint()
        y = p.get_unsigned_varint()
        z = p.get_varint()
        self.position = Vector3(x, y, z)

    def encode(self):
        p = Packet()
        p.put_varint(int(self.position.x))
        p.put_unsigned_varint(int(self.position.y))
        p.put_varint(int(self.position.z))
        self._raw = p.get_buffer()
