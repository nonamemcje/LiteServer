from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class SetPlayerGameTypePacket(DataPacket):
    NETWORK_ID = ProtocolInfo.SET_PLAYER_GAME_TYPE_PACKET

    def __init__(self, gamemode=0):
        super().__init__()
        self.gamemode = gamemode

    def encode(self):
        p = Packet()
        p.put_varint(self.gamemode)
        self._raw = p.get_buffer()

    def decode(self):
        p = Packet(self._raw)
        self.gamemode = p.get_varint()
