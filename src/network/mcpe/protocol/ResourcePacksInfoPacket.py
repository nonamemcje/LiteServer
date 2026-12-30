from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class ResourcePacksInfoPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.RESOURCE_PACKS_INFO_PACKET

    def __init__(self):
        super().__init__()
        self.must_accept = False
        self.has_scripts = False
        self.behaviour_packs = []
        self.resource_packs = []

    def encode(self):
        p = Packet()
        p.put_ubyte(1 if self.must_accept else 0)
        p.put_ubyte(1 if self.has_scripts else 0)
        p.put_ushort(len(self.behaviour_packs))
        for pack in self.behaviour_packs:
            p.put_string(pack["id"])
            p.put_string(pack["version"])
            p.put_ulong(pack["size"])
            p.put_string(pack["encryption_key"])
            p.put_string(pack["sub_pack_name"])
        p.put_ushort(len(self.resource_packs))
        for pack in self.resource_packs:
            p.put_string(pack["id"])
            p.put_string(pack["version"])
            p.put_ulong(pack["size"])
            p.put_string(pack["encryption_key"])
            p.put_string(pack["sub_pack_name"])
        self._raw = p.get_buffer()

    def decode(self):
        pass