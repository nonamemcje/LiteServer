from ..Command import Command


class GamemodeCommand(Command):
    MODES = {
        "0": (0, "Survival"), "s": (0, "Survival"), "survival": (0, "Survival"),
        "1": (1, "Creative"), "c": (1, "Creative"), "creative": (1, "Creative"),
        "2": (2, "Adventure"), "a": (2, "Adventure"), "adventure": (2, "Adventure"),
        "3": (3, "Spectator"), "sp": (3, "Spectator"), "spectator": (3, "Spectator"),
    }

    def __init__(self, server):
        super().__init__("gamemode", "Изменить режим игры")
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

    def execute(self, sender, args):
        from ...network.mcpe.protocol.SetPlayerGameTypePacket import SetPlayerGameTypePacket
        from ...network.mcpe.protocol.ContainerSetContentPacket import ContainerSetContentPacket
        from ...inventory.CreativeItems import get_creative_slots

        if not args:
            sender.send_message("Usage: /gamemode <0|1|2|3|s|c|a|sp> [player]")
            return

        mode_info = self.MODES.get(args[0].lower())
        if mode_info is None:
            sender.send_message(f"Unknown gamemode: {args[0]}")
            return

        gm_id, gm_name = mode_info

        if len(args) >= 2:
            target = self._find_player(args[1])
            if not target:
                sender.send_message(f"Player '{args[1]}' not found")
                return
            target_addr, target_sess = target
        else:
            sender_addr = getattr(sender, "addr", None)
            if sender_addr is None or sender_addr not in self.server.raknet.sessions:
                sender.send_message("Usage from console: /gamemode <mode> <player>")
                return
            target_addr = sender_addr
            target_sess = self.server.raknet.sessions[target_addr]

        target_sess["gamemode"] = gm_id

        pkt = SetPlayerGameTypePacket(gm_id)
        pkt.encode()
        batch = [(pkt.pid(), pkt._raw)]

        # Если включили креатив — обновим вкладку креатива
        if gm_id == 1:
            creative_pkt = ContainerSetContentPacket(ContainerSetContentPacket.WINDOW_ID_CREATIVE)
            creative_pkt.eid = 1
            creative_pkt.slots = get_creative_slots()
            creative_pkt.hotbar_slots = []
            creative_pkt.encode()
            batch.append((creative_pkt.pid(), creative_pkt._raw))

        self.server.raknet._send_batch(target_addr, batch)

        uname = target_sess.get("username", "Player")
        sender.send_message(f"Set {uname}'s game mode to {gm_name}")
