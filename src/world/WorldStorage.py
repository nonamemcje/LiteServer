import os
import re
import json
import zlib


class WorldStorage:
    DIM_NAMES = {0: "overworld", 1: "nether", 2: "end"}

    def __init__(self, world_dir="world"):
        self.world_dir = world_dir
        for name in self.DIM_NAMES.values():
            os.makedirs(os.path.join(world_dir, name, "chunks"), exist_ok=True)
        self.players_dir = os.path.join(world_dir, "players")
        os.makedirs(self.players_dir, exist_ok=True)

    def _chunk_path(self, dimension, chunk_x, chunk_z):
        name = self.DIM_NAMES.get(dimension, "overworld")
        return os.path.join(self.world_dir, name, "chunks", f"c.{chunk_x}.{chunk_z}.bin")

    def save_chunk(self, dimension, chunk_x, chunk_z, extra_payload):
        path = self._chunk_path(dimension, chunk_x, chunk_z)
        with open(path, "wb") as f:
            f.write(zlib.compress(extra_payload))

    def load_chunk(self, dimension, chunk_x, chunk_z):
        path = self._chunk_path(dimension, chunk_x, chunk_z)
        if not os.path.exists(path):
            return None
        with open(path, "rb") as f:
            return zlib.decompress(f.read())

    def save_all(self, dimension, chunks):
        """chunks — словарь {(cx, cz): payload}."""
        for (cx, cz), payload in chunks.items():
            self.save_chunk(dimension, cx, cz, payload)

    def _player_path(self, username):
        safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", username.lower())
        return os.path.join(self.players_dir, f"{safe_name}.json")

    def save_player_data(self, username, data):
        if not username:
            return
        path = self._player_path(username)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load_player_data(self, username):
        if not username:
            return {}
        path = self._player_path(username)
        if not os.path.exists(path):
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
