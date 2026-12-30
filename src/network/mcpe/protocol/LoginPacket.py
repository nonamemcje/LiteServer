import struct
import json
import base64
from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo


class LoginPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.LOGIN_PACKET

    def __init__(self):
        super().__init__()
        self.protocol = ProtocolInfo.CURRENT_PROTOCOL
        self.game_edition = 0
        self.connection_request = b""
        self.auth_info_json = b""
        self.client_data_jwt = b""
        self.username = ""
        self.client_uuid = ""

    def decode(self):
        p = Packet(self._raw)
        self.protocol = p.get_uint()
        self.game_edition = p.get_ubyte()
        self.connection_request = p.get_byte_array()

        cr = self.connection_request
        offset = 0
        auth_len = struct.unpack("<I", cr[offset:offset + 4])[0]
        offset += 4
        self.auth_info_json = cr[offset:offset + auth_len]
        offset += auth_len

        client_len = struct.unpack("<I", cr[offset:offset + 4])[0]
        offset += 4
        self.client_data_jwt = cr[offset:offset + client_len]

        self._parse_tokens()

    def _parse_tokens(self):
        try:
            chain_data = json.loads(self.auth_info_json.decode("utf-8"))
            for token in chain_data.get("chain", []):
                parts = token.split(".")
                if len(parts) >= 2:
                    payload = parts[1] + "=" * ((4 - len(parts[1]) % 4) % 4)
                    data = json.loads(base64.urlsafe_b64decode(payload))
                    extra = data.get("extraData")
                    if extra:
                        self.username = extra.get("displayName", self.username)
                        self.client_uuid = extra.get("identity", self.client_uuid)
        except Exception:
            pass

    def encode(self):
        p = Packet()
        p.put_uint(self.protocol)
        p.put_ubyte(self.game_edition)
        p.put_byte_array(self.connection_request)
        self._raw = p.get_buffer()

    def get_auth_info(self):
        return json.loads(self.auth_info_json.decode("utf-8"))

    def get_client_data(self):
        return json.loads(self.client_data_jwt.decode("utf-8"))
