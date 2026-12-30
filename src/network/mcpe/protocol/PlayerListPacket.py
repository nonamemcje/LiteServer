from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class PlayerListPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.PLAYER_LIST_PACKET

    TYPE_ADD = 0
    TYPE_REMOVE = 1

    def __init__(self):
        super().__init__()
        self.type = self.TYPE_ADD
        self.players = []

    def encode(self):
        p = Packet()
        p.put_byte(self.type)
        p.put_varint(len(self.players))
        for entry in self.players:
            p.put(entry["uuid"])
            if self.type == self.TYPE_ADD:
                p.put_varint(entry["entity_unique_id"])
                p.put_string(entry["username"])
                p.put_string(entry["skin_id"])
                p.put_string(entry["skin_data"])
        self._raw = p.get_buffer()

    def decode(self):
        pass