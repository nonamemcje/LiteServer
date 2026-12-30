from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo

class ContainerSetSlotPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.CONTAINER_SET_SLOT_PACKET

    def __init__(self):
        super().__init__()
        self.window_id = 0
        self.slot = 0
        self.hotbar_slot = 0
        self.item = (0, 0, 0, b"")
        self.select_slot = 0

    def decode(self):
        p = Packet(self._raw)
        self.window_id = p.get_ubyte()
        self.slot = p.get_varint()
        self.hotbar_slot = p.get_varint()
        self.item = p.get_slot()
        try:
            self.select_slot = p.get_ubyte()
        except ValueError:
            self.select_slot = 0

    def encode(self):
        p = Packet()
        p.put_ubyte(self.window_id)
        p.put_varint(self.slot)
        p.put_varint(self.hotbar_slot)
        p.put_slot(*self.item)
        p.put_ubyte(self.select_slot)
        self._raw = p.get_buffer()