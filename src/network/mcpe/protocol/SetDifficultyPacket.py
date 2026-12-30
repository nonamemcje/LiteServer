from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class SetDifficultyPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.SET_DIFFICULTY_PACKET

    DIFFICULTY_PEACEFUL = 0
    DIFFICULTY_EASY = 1
    DIFFICULTY_NORMAL = 2
    DIFFICULTY_HARD = 3

    def __init__(self, difficulty=DIFFICULTY_NORMAL):
        super().__init__()
        self.difficulty = difficulty

    def encode(self):
        p = Packet()
        p.put_varint(self.difficulty)
        self._raw = p.get_buffer()

    def decode(self):
        p = Packet(self._raw)
        self.difficulty = p.get_varint()