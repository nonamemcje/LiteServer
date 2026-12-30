from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class PlayStatusPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.PLAY_STATUS_PACKET

    LOGIN_SUCCESS = 0
    LOGIN_FAILED_CLIENT_OLD = 1
    LOGIN_FAILED_SERVER_OLD = 2
    PLAYER_SPAWN = 3
    LOGIN_FAILED_INVALID_TENANT = 4
    LOGIN_FAILED_VANILLA_EDU = 5
    LOGIN_FAILED_EDU_VANILLA = 6
    LOGIN_FAILED_SERVER_FULL = 7

    def __init__(self, status=0):
        super().__init__()
        self.status = status

    def decode(self):
        p = Packet(self._raw)
        self.status = p.get_int()

    def encode(self):
        p = Packet()
        p.put_int(self.status)
        self._raw = p.get_buffer()