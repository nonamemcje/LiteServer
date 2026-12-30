from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo
from ....math.Vector3 import Vector3


class AddPlayerPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.ADD_PLAYER_PACKET

    def __init__(self):
        super().__init__()
        self.uuid = b"\x00" * 16
        self.username = "Player"
        self.entity_unique_id = 1
        self.entity_runtime_id = 1
        self.position = Vector3(0.0, 64.0, 0.0)
        self.pitch = 0.0
        self.yaw = 0.0
        self.head_yaw = 0.0
        self.item = (0, 0, 0)
        self.metadata = []

    def encode(self):
        p = Packet()
        p.put(self.uuid)
        p.put_string(self.username)
        p.put_varint(self.entity_unique_id)
        p.put_varint(self.entity_runtime_id)
        p.put_float(self.position.x)
        p.put_float(self.position.y)
        p.put_float(self.position.z)
        p.put_float(self.pitch)
        p.put_float(self.yaw)
        p.put_float(self.head_yaw)
        p.put_varint(self.item[0])
        p.put_varint(self.item[1])
        p.put_varint(self.item[2])
        p.put_varint(len(self.metadata))
        for key, type_, value in self.metadata:
            p.put_unsigned_varint(key)
            p.put_unsigned_varint(type_)
            if type_ == 0:
                p.put_byte(value)
            elif type_ == 1:
                p.put_short(value)
            elif type_ == 2:
                p.put_int(value)
            elif type_ == 3:
                p.put_float(value)
            elif type_ == 4:
                p.put_string(value)
        self._raw = p.get_buffer()

    def decode(self):
        pass