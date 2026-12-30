from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo
from ....math.Vector3 import Vector3


class UpdateBlockPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.UPDATE_BLOCK_PACKET

    FLAG_NONE = 0
    FLAG_NEIGHBORS = 1
    FLAG_NETWORK = 2
    FLAG_NOGRAPHIC = 4
    FLAG_PRIORITY = 8

    def __init__(self):
        super().__init__()
        self.position = Vector3(0, 0, 0)
        self.block_id = 0
        self.block_data = 0
        self.flags = self.FLAG_NONE

    def encode(self):
        p = Packet()
        p.put_varint(int(self.position.x))
        p.put_varint(int(self.position.y))
        p.put_varint(int(self.position.z))
        p.put_unsigned_varint(self.block_id)
        p.put_unsigned_varint(self.block_data)
        p.put_unsigned_varint(self.flags)
        self._raw = p.get_buffer()

    def decode(self):
        p = Packet(self._raw)
        self.position = Vector3(p.get_varint(), p.get_varint(), p.get_varint())
        self.block_id = p.get_unsigned_varint()
        self.block_data = p.get_unsigned_varint()
        self.flags = p.get_unsigned_varint()