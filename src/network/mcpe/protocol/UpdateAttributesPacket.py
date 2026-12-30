from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class UpdateAttributesPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.UPDATE_ATTRIBUTES_PACKET

    def __init__(self):
        super().__init__()
        self.entity_id = 1
        self.entries = []  # list of (min_val, max_val, current_val, default_val, name)

    def encode(self):
        p = Packet()
        p.put_unsigned_varint(self.entity_id)
        p.put_unsigned_varint(len(self.entries))
        for min_v, max_v, val, default_v, name in self.entries:
            p.put_float(float(min_v))
            p.put_float(float(max_v))
            p.put_float(float(val))
            p.put_float(float(default_v))
            p.put_string(name)
        self._raw = p.get_buffer()

    def decode(self):
        pass