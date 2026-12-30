import json
from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo

class SetCommandsEnabledPacket(DataPacket):
    NETWORK_ID = 0x3B

    def __init__(self, enabled=True):
        super().__init__()
        self.enabled = enabled

    def encode(self):
        p = Packet()
        p.put_ubyte(1 if self.enabled else 0)
        self._raw = p.get_buffer()

    def decode(self):
        pass

class AvailableCommandsPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.AVAILABLE_COMMANDS_PACKET

    def __init__(self, commands_dict=None):
        super().__init__()
        self.commands_dict = commands_dict or {}

    def encode(self):
        p = Packet()
        p.put_string(json.dumps(self.commands_dict, separators=(",", ":")))
        p.put_string("")
        self._raw = p.get_buffer()

    def decode(self):
        pass

class CommandStepPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.COMMAND_STEP_PACKET

    def __init__(self):
        super().__init__()
        self.command = ""
        self.overload = ""
        self.uvarint1 = 0
        self.current_step = 0
        self.done = False
        self.client_id = 0
        self.input_json = None
        self.output_json = ""

    def decode(self):
        p = Packet(self._raw)
        self.command = p.get_string()
        self.overload = p.get_string()
        self.uvarint1 = p.get_unsigned_varint()
        self.current_step = p.get_unsigned_varint()
        self.done = p.get_ubyte() != 0
        self.client_id = p.get_unsigned_varint()
        raw_input = p.get_string()
        self.input_json = json.loads(raw_input) if raw_input and raw_input != "null" else None
        self.output_json = p.get_string()

    def encode(self):
        pass
