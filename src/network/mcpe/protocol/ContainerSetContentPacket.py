from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class ContainerSetContentPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.CONTAINER_SET_CONTENT_PACKET

    WINDOW_ID_PLAYER = 0
    WINDOW_ID_ARMOR = 0x78     # 120
    WINDOW_ID_CREATIVE = 0x79  # 121
    WINDOW_ID_HOTBAR = 0x7A    # 122

    def __init__(self, window_id=WINDOW_ID_PLAYER):
        super().__init__()
        self.window_id = window_id
        self.eid = 0
        self.slots = []         # list of (item_id, damage, count, nbt)
        self.hotbar_slots = []  # list of int

    def encode(self):
        p = Packet()
        p.put_unsigned_varint(self.window_id)
        p.put_varint(self.eid)
        p.put_unsigned_varint(len(self.slots))
        for item_id, damage, count, nbt in self.slots:
            p.put_slot(item_id, damage, count, nbt)
        p.put_unsigned_varint(len(self.hotbar_slots))
        for slot in self.hotbar_slots:
            p.put_varint(slot)
        self._raw = p.get_buffer()


    def decode(self):
        p = Packet(self._raw)
        self.window_id = p.get_unsigned_varint()
        self.eid = p.get_varint()
        count = p.get_unsigned_varint()
        self.slots = [p.get_slot() for _ in range(count)]
        if self.window_id == self.WINDOW_ID_PLAYER:
            hotbar_count = p.get_unsigned_varint()
            self.hotbar_slots = [p.get_varint() for _ in range(hotbar_count)]
