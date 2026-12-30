class Inventory:
    def __init__(self, size=36):
        self.size = size
        self.slots = [None] * size  # None или dict {"id": int, "damage": int, "count": int, "nbt": bytes}

    def get_item(self, slot):
        if 0 <= slot < self.size:
            return self.slots[slot]
        return None

    def set_item(self, slot, item):
        if 0 <= slot < self.size:
            self.slots[slot] = item

    def clear(self):
        self.slots = [None] * self.size

    def to_list(self):
        result = []
        for item in self.slots:
            if not item or item.get("id", 0) <= 0 or item.get("count", 0) <= 0:
                result.append(None)
            else:
                nbt = item.get("nbt", b"")
                result.append({
                    "id": int(item["id"]),
                    "damage": int(item.get("damage", 0)),
                    "count": int(item["count"]),
                    "nbt_hex": nbt.hex() if isinstance(nbt, (bytes, bytearray)) else "",
                })
        return result

    def from_list(self, data):
        self.clear()
        if not isinstance(data, list):
            return
        for i in range(min(self.size, len(data))):
            entry = data[i]
            if not entry:
                continue
            item_id = int(entry.get("id", 0))
            count = int(entry.get("count", 0))
            if item_id <= 0 or count <= 0:
                continue
            damage = int(entry.get("damage", 0))
            nbt_hex = entry.get("nbt_hex", "")
            nbt = bytes.fromhex(nbt_hex) if nbt_hex else b""
            self.slots[i] = {
                "id": item_id,
                "damage": damage,
                "count": count,
                "nbt": nbt,
            }

    def to_network_slots(self):
        net_slots = []
        for item in self.slots:
            if not item or item.get("id", 0) <= 0 or item.get("count", 0) <= 0:
                net_slots.append((0, 0, 0, b""))
            else:
                net_slots.append((
                    int(item["id"]),
                    int(item.get("damage", 0)),
                    int(item["count"]),
                    item.get("nbt", b""),
                ))
        return net_slots
