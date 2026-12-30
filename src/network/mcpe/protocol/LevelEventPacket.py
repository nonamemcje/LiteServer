from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo

class LevelEventPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.LEVEL_EVENT_PACKET

    EVENT_PARTICLE_DESTROY = 2001

    def __init__(self, evid=0, x=0.0, y=0.0, z=0.0, data=0):
        super().__init__()
        self.evid = evid
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)
        self.data = int(data)

    def encode(self):
        p = Packet()
        p.put_varint(self.evid)
        p.put_float(self.x)
        p.put_float(self.y)
        p.put_float(self.z)
        p.put_varint(self.data)
        self._raw = p.get_buffer()

    def decode(self):
        p = Packet(self._raw)
        self.evid = p.get_varint()
        self.x = p.get_float()
        self.y = p.get_float()
        self.z = p.get_float()
        self.data = p.get_varint()
