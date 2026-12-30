from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo

class MobEquipmentPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.MOB_EQUIPMENT_PACKET

    def __init__(self):
        super().__init__()
        self.entity_runtime_id = 1
        self.item = (0, 0, 0, b"")
        self.slot = 0
        self.selected_slot = 0
        self.window_id = 0

    def decode(self):
        p = Packet(self._raw)
        self.entity_runtime_id = p.get_unsigned_varint()
        self.item = p.get_slot()
        self.slot = p.get_ubyte()
        self.selected_slot = p.get_ubyte()
        try:
            self.window_id = p.get_ubyte()
        except ValueError:
            self.window_id = 0

    def encode(self):
        p = Packet()
        p.put_unsigned_varint(self.entity_runtime_id)
        p.put_slot(*self.item)
        p.put_ubyte(self.slot)
        p.put_ubyte(self.selected_slot)
        p.put_ubyte(self.window_id)
        self._raw = p.get_buffer()
