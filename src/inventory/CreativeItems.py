import os
import json

_JSON_PATH = os.path.join(os.path.dirname(__file__), "creativeitems.json")
_CACHED_SLOTS = None

def get_creative_slots():
    global _CACHED_SLOTS
    if _CACHED_SLOTS is not None:
        return _CACHED_SLOTS

    slots = []
    has_end_crystal = False

    if os.path.exists(_JSON_PATH):
        with open(_JSON_PATH, "r", encoding="utf-8") as f:
            items = json.load(f)
        for entry in items:
            item_id = int(entry.get("id", 0))
            damage = int(entry.get("damage", 0))
            count = int(entry.get("count", 1))
            nbt_hex = entry.get("nbt_hex", "")
            nbt = bytes.fromhex(nbt_hex) if nbt_hex else b""
            if item_id == 426:
                has_end_crystal = True
            slots.append((item_id, damage, count, nbt))

    if not has_end_crystal:
        slots.append((426, 0, 1, b""))  # Кристалл Края

    _CACHED_SLOTS = slots
    return _CACHED_SLOTS
