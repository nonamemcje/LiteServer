import math
from ..Command import Command


class TpCommand(Command):
    def __init__(self, server):
        super().__init__("tp", "Телепортация игрока")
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

    def _teleport_player(self, target_addr, target_sess, x, y, z, yaw=None, pitch=None):
        from ...math.Vector3 import Vector3
        from ...network.mcpe.protocol.MovePlayerPacket import MovePlayerPacket

        pos = Vector3(float(x), float(y), float(z))
        old_pos = target_sess.get("position")
        if yaw is None:
            yaw = target_sess.get("yaw", 0.0)
        if pitch is None:
            pitch = target_sess.get("pitch", 0.0)

        target_sess["position"] = pos
        target_sess["yaw"] = yaw
        target_sess["pitch"] = pitch

        # Подгружаем чанки вокруг новой точки
        cx = math.floor(pos.x / 16)
        cz = math.floor(pos.z / 16)
        target_sess["last_chunk"] = (cx, cz)
        self.server.raknet._send_chunks_around(target_addr, cx, cz)

        pkt = MovePlayerPacket()
        pkt.entity_runtime_id = 1
        pkt.position = pos
        pkt.yaw = yaw
        pkt.head_yaw = yaw
        pkt.pitch = pitch
        pkt.mode = MovePlayerPacket.MODE_TELEPORT
        pkt.on_ground = False
        pkt.encode()

        self.server.raknet._send_batch(target_addr, [(pkt.pid(), pkt._raw)])

    def execute(self, sender, args):
        from ...math.Vector3 import Vector3

        sender_addr = getattr(sender, "addr", None)

        if len(args) == 1:
            # /tp <target_player>
            if sender_addr is None or sender_addr not in self.server.raknet.sessions:
                sender.send_message("Usage from console: /tp <player> <target|x y z>")
                return
            dest = self._find_player(args[0])
            if not dest:
                sender.send_message(f"Player '{args[0]}' not found")
                return
            _, dest_sess = dest
            dest_pos = dest_sess.get("position", Vector3(0.0, 75.0, 0.0))
            src_sess = self.server.raknet.sessions[sender_addr]
            self._teleport_player(sender_addr, src_sess, dest_pos.x, dest_pos.y, dest_pos.z)
            sender.send_message(f"Teleported to {dest_sess.get('username', 'Player')}")

        elif len(args) == 2:
            # /tp <player> <target_player>
            src = self._find_player(args[0])
            if not src:
                sender.send_message(f"Player '{args[0]}' not found")
                return
            dest = self._find_player(args[1])
            if not dest:
                sender.send_message(f"Player '{args[1]}' not found")
                return
            src_addr, src_sess = src
            _, dest_sess = dest
            dest_pos = dest_sess.get("position", Vector3(0.0, 75.0, 0.0))
            self._teleport_player(src_addr, src_sess, dest_pos.x, dest_pos.y, dest_pos.z)
            sender.send_message(
                f"Teleported {src_sess.get('username', 'Player')} to {dest_sess.get('username', 'Player')}"
            )

        elif len(args) == 3:
            # /tp <x> <y> <z>
            if sender_addr is None or sender_addr not in self.server.raknet.sessions:
                sender.send_message("Usage from console: /tp <player> <x> <y> <z>")
                return
            try:
                x, y, z = float(args[0]), float(args[1]), float(args[2])
            except ValueError:
                sender.send_message("Coordinates must be numbers")
                return
            src_sess = self.server.raknet.sessions[sender_addr]
            self._teleport_player(sender_addr, src_sess, x, y, z)
            sender.send_message(f"Teleported to {x:.1f}, {y:.1f}, {z:.1f}")

        elif len(args) == 4:
            # /tp <player> <x> <y> <z>
            src = self._find_player(args[0])
            if not src:
                sender.send_message(f"Player '{args[0]}' not found")
                return
            try:
                x, y, z = float(args[1]), float(args[2]), float(args[3])
            except ValueError:
                sender.send_message("Coordinates must be numbers")
                return
            src_addr, src_sess = src
            self._teleport_player(src_addr, src_sess, x, y, z)
            sender.send_message(
                f"Teleported {src_sess.get('username', 'Player')} to {x:.1f}, {y:.1f}, {z:.1f}"
            )
        else:
            sender.send_message("Usage: /tp [player] <target|x y z>")
