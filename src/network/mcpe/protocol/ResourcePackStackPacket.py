from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class ResourcePackStackPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.RESOURCE_PACK_STACK_PACKET

    def __init__(self):
        super().__init__()
        self.must_accept = False
        self.behaviour_packs = []
        self.resource_packs = []

    def encode(self):
        p = Packet()
        p.put_ubyte(1 if self.must_accept else 0)
        p.put_unsigned_varint(len(self.behaviour_packs))
        for pack in self.behaviour_packs:
            p.put_string(pack["id"])
            p.put_string(pack["version"])
            p.put_string(pack.get("sub_pack_name", ""))
        p.put_unsigned_varint(len(self.resource_packs))
        for pack in self.resource_packs:
            p.put_string(pack["id"])
            p.put_string(pack["version"])
            p.put_string(pack.get("sub_pack_name", ""))
        self._raw = p.get_buffer()

    def decode(self):
        pass
