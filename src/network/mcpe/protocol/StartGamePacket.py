from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo

class StartGamePacket(DataPacket):
    NETWORK_ID = ProtocolInfo.START_GAME_PACKET

    def __init__(self):
        super().__init__()
        self.entity_unique_id = 1
        self.entity_runtime_id = 1
        self.player_gamemode = 1          # 0 survival, 1 creative
        self.entity_position = (0.0, 75.0, 0.0)
        self.yaw = 0.0
        self.pitch = 0.0
        self.seed = 12345
        self.dimension = 0
        self.generator = 1
        self.world_gamemode = 1
        self.difficulty = 1
        self.spawn_position = (0, 75 + 2, 0)
        self.achievements_disabled = True
        self.time = 0
        self.edu_mode = False
        self.rain_level = 0.0
        self.lightning_level = 0.0
        self.is_multiplayer = True
        self.broadcast_to_lan = True
        self.broadcast_to_xbl = False
        self.commands_enabled = True
        self.texture_packs_required = False
        self.game_rules = []
        self.level_id = "world"
        self.world_name = "LiteServer"
        self.premium_world_template_id = ""
        self.is_trial = False
        self.current_tick = 0
        self.enchantment_seed = 0

    def encode(self):
        p = Packet()
        p.put_varint(self.entity_unique_id)
        p.put_unsigned_varint(self.entity_runtime_id)
        p.put_varint(self.player_gamemode)
        p.put_float(self.entity_position[0])
        p.put_float(self.entity_position[1])
        p.put_float(self.entity_position[2])
        p.put_float(self.yaw)
        p.put_float(self.pitch)
        p.put_varint(self.seed)
        p.put_varint(self.dimension)
        p.put_varint(self.generator)
        p.put_varint(self.world_gamemode)
        p.put_varint(self.difficulty)
        p.put_varint(self.spawn_position[0])
        p.put_unsigned_varint(self.spawn_position[1])
        p.put_varint(self.spawn_position[2])
        p.put_ubyte(1 if self.achievements_disabled else 0)
        p.put_varint(self.time)
        p.put_ubyte(1 if self.edu_mode else 0)
        p.put_float(self.rain_level)
        p.put_float(self.lightning_level)
        p.put_ubyte(1 if self.is_multiplayer else 0)
        p.put_ubyte(1 if self.broadcast_to_lan else 0)
        p.put_ubyte(1 if self.broadcast_to_xbl else 0)
        p.put_ubyte(1 if self.commands_enabled else 0)
        p.put_ubyte(1 if self.texture_packs_required else 0)
        p.put_unsigned_varint(len(self.game_rules))
        for rule in self.game_rules:
            p.put_string(rule["name"])
            p.put_unsigned_varint(rule["type"])
            if rule["type"] == 1:
                p.put_ubyte(1 if rule["value"] else 0)
            elif rule["type"] == 2:
                p.put_varint(rule["value"])
            elif rule["type"] == 3:
                p.put_float(rule["value"])
        p.put_string(self.level_id)
        p.put_string(self.world_name)
        p.put_string(self.premium_world_template_id)
        p.put_ubyte(1 if self.is_trial else 0)
        p.put_long(self.current_tick)
        p.put_varint(self.enchantment_seed)
        self._raw = p.get_buffer()

    def decode(self):
        pass