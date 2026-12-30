from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo
from ....math.Vector3 import Vector3

class PlayerActionPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.PLAYER_ACTION_PACKET

    ACTION_START_BREAK = 0
    ACTION_ABORT_BREAK = 1
    ACTION_STOP_BREAK = 2
    ACTION_GET_UPDATED_BLOCK = 3
    ACTION_DROP_ITEM = 4
    ACTION_START_SLEEPING = 5
    ACTION_STOP_SLEEPING = 6
    ACTION_RESPAWN = 7
    ACTION_JUMP = 8
    ACTION_START_SPRINT = 9
    ACTION_STOP_SPRINT = 10
    ACTION_START_SNEAK = 11
    ACTION_STOP_SNEAK = 12
    ACTION_START_GLIDE = 13
    ACTION_STOP_GLIDE = 14
    ACTION_START_FLY = 15
    ACTION_STOP_FLY = 16
    ACTION_START_SWIM = 17
    ACTION_STOP_SWIM = 18

    def __init__(self):
        super().__init__()
        self.entity_runtime_id = 1
        self.action = self.ACTION_START_BREAK
        self.position = Vector3(0, 0, 0)
        self.face = 0

    def decode(self):
        p = Packet(self._raw)
        self.entity_runtime_id = p.get_unsigned_varint()
        self.action = p.get_varint()
        x = p.get_varint()
        y = p.get_unsigned_varint()
        z = p.get_varint()
        self.position = Vector3(x, y, z)
        self.face = p.get_varint()

    def encode(self):
        p = Packet()
        p.put_unsigned_varint(self.entity_runtime_id)
        p.put_varint(self.action)
        p.put_varint(int(self.position.x))
        p.put_unsigned_varint(int(self.position.y))
        p.put_varint(int(self.position.z))
        p.put_varint(self.face)
        self._raw = p.get_buffer()