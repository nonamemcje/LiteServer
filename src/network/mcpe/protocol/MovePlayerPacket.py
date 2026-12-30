from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo
from ....math.Vector3 import Vector3


class MovePlayerPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.MOVE_PLAYER_PACKET

    MODE_NORMAL = 0
    MODE_RESET = 1
    MODE_TELEPORT = 2
    MODE_PITCH = 3

    def __init__(self):
        super().__init__()
        self.entity_runtime_id = 1
        self.position = Vector3(0.0, 0.0, 0.0)
        self.pitch = 0.0
        self.yaw = 0.0
        self.head_yaw = 0.0
        self.mode = self.MODE_NORMAL
        self.on_ground = True
        self.riding_eid = 0

    def decode(self):
        p = Packet(self._raw)
        self.entity_runtime_id = p.get_unsigned_varint()
        x = p.get_float()
        y = p.get_float()
        z = p.get_float()
        self.position = Vector3(x, y, z)
        self.pitch = p.get_float()
        self.yaw = p.get_float()
        self.head_yaw = p.get_float()
        self.mode = p.get_ubyte()
        self.on_ground = p.get_ubyte() != 0
        try:
            self.riding_eid = p.get_unsigned_varint()
        except ValueError:
            self.riding_eid = 0

    def encode(self):
        p = Packet()
        p.put_unsigned_varint(self.entity_runtime_id)
        p.put_float(float(self.position.x))
        p.put_float(float(self.position.y))
        p.put_float(float(self.position.z))
        p.put_float(float(self.pitch))
        p.put_float(float(self.yaw))
        p.put_float(float(self.head_yaw))
        p.put_ubyte(self.mode)
        p.put_ubyte(1 if self.on_ground else 0)
        p.put_unsigned_varint(self.riding_eid)
        self._raw = p.get_buffer()