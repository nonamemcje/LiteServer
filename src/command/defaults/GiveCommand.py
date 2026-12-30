from ..Command import Command


class GiveCommand(Command):
    def __init__(self, server):
        super().__init__("give", "Выдать предмет игроку")
        self.server = server

    def _find_player(self, name_query):
        q = name_query.lower()
        exact = None
        partial = None
        for addr, sess in self.server.raknet.sessions.items():
            if sess.get("state") != "HANDSHAKE_DONE":
                continue
            uname = sess.get("username", "")
            if uname.lower() == q:
                exact = (addr, sess)
                break
            if uname.lower().startswith(q) and partial is None:
                partial = (addr, sess)
        return exact or partial

    def _sync_inventory(self, addr, inv):
        from ...network.mcpe.protocol.ContainerSetContentPacket import ContainerSetContentPacket
        from ...network.mcpe.protocol.ContainerSetSlotPacket import ContainerSetSlotPacket

        net_slots = inv.to_network_slots()

        inv_pkt = ContainerSetContentPacket(ContainerSetContentPacket.WINDOW_ID_PLAYER)
        inv_pkt.eid = 1
        inv_pkt.slots = net_slots
        inv_pkt.hotbar_slots = [i + 9 for i in range(9)]
        inv_pkt.encode()

        hotbar_pkt = ContainerSetContentPacket(ContainerSetContentPacket.WINDOW_ID_HOTBAR)
        hotbar_pkt.eid = 1
        hotbar_pkt.slots = net_slots[:9]
        hotbar_pkt.hotbar_slots = []
        hotbar_pkt.encode()

        batch = [
            (inv_pkt.pid(), inv_pkt._raw),
            (hotbar_pkt.pid(), hotbar_pkt._raw),
        ]

        for slot_idx in range(9):
            item = inv.get_item(slot_idx)
            sp = ContainerSetSlotPacket()
            sp.window_id = 0
            sp.slot = slot_idx
            sp.hotbar_slot = slot_idx
            if item:
                sp.item = (
                    int(item["id"]),
                    int(item.get("damage", 0)),
                    int(item.get("count", 1)),
                    item.get("nbt", b""),
                )
            else:
                sp.item = (0, 0, 0, b"")
            sp.select_slot = 0
            sp.encode()
            batch.append((sp.pid(), sp._raw))

        self.server.raknet._send_batch(addr, batch)

    def execute(self, sender, args):
        if len(args) < 2:
            sender.send_message("Usage: /give <player> <id[:meta]> [count] [meta]")
            return

        target = self._find_player(args[0])
        if not target:
            sender.send_message(f"Player '{args[0]}' not found")
            return
        target_addr, target_sess = target

        raw_item = args[1]
        damage = 0
        try:
            if ":" in raw_item:
                id_str, dmg_str = raw_item.split(":", 1)
                item_id = int(id_str)
                damage = int(dmg_str)
            else:
                item_id = int(raw_item)
            count = int(args[2]) if len(args) >= 3 else 1
            if len(args) >= 4:
                damage = int(args[3])
        except ValueError:
            sender.send_message("Item ID, count and meta must be numbers")
            return

        if item_id <= 0 or count <= 0:
            sender.send_message("Item ID and count must be > 0")
            return

        inv = target_sess.get("inventory")
        if inv is None:
            sender.send_message("Target player has no inventory")
            return

        remaining = count
        # Сначала пытаемся доложить в существующие стаки (макс. 64)
        for slot_idx in range(inv.size):
            if remaining <= 0:
                break
            cur = inv.get_item(slot_idx)
            if cur and cur["id"] == item_id and cur.get("damage", 0) == damage and not cur.get("nbt"):
                space = 64 - cur["count"]
                if space > 0:
                    add = min(space, remaining)
                    cur["count"] += add
                    remaining -= add

        # Остаток кладём в пустые слоты
        for slot_idx in range(inv.size):
            if remaining <= 0:
                break
            if inv.get_item(slot_idx) is None:
                add = min(64, remaining)
                inv.set_item(slot_idx, {
                    "id": item_id,
                    "damage": damage,
                    "count": add,
                    "nbt": b"",
                })
                remaining -= add

        self._sync_inventory(target_addr, inv)
        uname = target_sess.get("username", "Player")
        given = count - remaining
        sender.send_message(f"Gave {given} of {item_id}:{damage} to {uname}")
