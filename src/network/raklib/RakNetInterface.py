import os
import socket
import struct
import time
import zlib
import traceback
import uuid as uuid_lib
from ...utils.Logger import get_logger
from ...world.generator.SimpleGenerator import SimpleGenerator
from ...world.WorldStorage import WorldStorage
from ...event.PlayerJoinEvent import PlayerJoinEvent
from ...event.PlayerQuitEvent import PlayerQuitEvent
from ...event.ChatEvent import ChatEvent
from ...event.PlayerMoveEvent import PlayerMoveEvent
from ...event.BlockBreakEvent import BlockBreakEvent
# Для создания пулов
from concurrent.futures import ProcessPoolExecutor

MAGIC = bytes.fromhex("00ffff00fefefefefdfdfdfd12345678")


def _read_address(data, offset):
    version = data[offset]
    offset += 1
    if version == 4:
        ip = ".".join(str(b ^ 0xFF) for b in data[offset:offset + 4])
        offset += 4
        port = struct.unpack(">H", data[offset:offset + 2])[0]
        offset += 2
    elif version == 6:
        ip = ":".join(
            f"{data[offset + i] ^ 0xFF:02x}{data[offset + i + 1] ^ 0xFF:02x}"
            for i in range(0, 16, 2)
        )
        offset += 16
        port = struct.unpack(">H", data[offset:offset + 2])[0]
        offset += 2
    else:
        raise ValueError(f"Unknown address version: {version}")
    return ip, port, offset


def _write_address(ip, port):
    parts = [int(x) ^ 0xFF for x in ip.split(".")]
    return b"\x04" + bytes(parts) + struct.pack(">H", port)


class RakNetInterface:
    def __init__(self, server, port=19132):
        self.server = server
        self.logger = get_logger("RakNet")
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("0.0.0.0", port))
        self.sock.setblocking(False)
        self.server_guid = int(time.time()) & 0xFFFFFFFFFFFFFFFF
        self.sessions = {}
        self.generator = SimpleGenerator(seed=12345)
        self.world_storage = WorldStorage()
        self.chunks = {}
        self.logger.info(f"Minecraft: PE Server starting on port: {port}")
        # Потоковая загрузка чанков
        self.gen_pool = ProcessPoolExecutor(
            max_workers=os.cpu_count() or 4,
            initializer=_init_worker,
        )
        self.compressed_chunks = {}
        self.generating = {}  # (cx, cz) -> Future

    def tick(self):
        self.server.load_monitor.measure("raknet_recv", self._recv_loop)
        now = time.time()
        for addr, sess in list(self.sessions.items()):
            if sess.get("state") != "HANDSHAKE_DONE":
                continue
            if now - sess.get("last_seen", now) > 30:
                self.logger.info(f"Session timeout for {addr}")
                self._remove_session(addr)
                continue

            queue = sess.get("chunk_queue")
            if queue:
                sent_this_tick = 0
                i = 0
                while i < len(queue) and sent_this_tick < 3:
                    cx, cz = queue[i]
                    key = (cx, cz)

                    comp = self.compressed_chunks.get(key)
                    if comp is None:
                        fut = self.generating.get(key)
                        if fut is None:
                            self.generating[key] = self.gen_pool.submit(
                                _generate_chunk_worker, self.generator.seed, self.generator.dimension, cx, cz
                            )
                            i += 1
                            continue
                        elif fut.done():
                            _, _, extra, comp = fut.result()
                            del self.generating[key]
                            self.chunks[key] = extra
                            self.compressed_chunks[key] = comp
                        else:
                            i += 1
                            continue

                    # Готовый сжатый чанк отправляем сразу без сжатия в главном потоке
                    queue.pop(i)
                    self._send_frame_set(addr, comp, ordered=True)
                    sent_this_tick += 1
            
            # Авто-досыл потерянных кусков чанков (если клиент не прислал ACK за 0.5 сек)
            unacked = sess.get("unacked")
            if unacked:
                resent = 0
                for seq, (ts, raw_pkt) in list(unacked.items()):
                    age = now - ts
                    if age > 3.0:
                        unacked.pop(seq, None)
                    elif age > 0.3:
                        self.sock.sendto(raw_pkt, addr)
                        resent += 1
                        if resent >= 60:
                            break

    def _recv_loop(self):
        while True:
            try:
                data, addr = self.sock.recvfrom(2048)
            except (BlockingIOError, OSError):
                break
            self._handle(data, addr)

    @staticmethod
    def _encode_varint(value):
        out = bytearray()
        while True:
            b = value & 0x7F
            value >>= 7
            if value:
                out.append(b | 0x80)
            else:
                out.append(b)
                break
        return bytes(out)

    @staticmethod
    def _decode_varint(data, offset):
        result = 0
        shift = 0
        while True:
            b = data[offset]
            offset += 1
            result |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
        return result, offset

    def _send_ack(self, addr, seq_num):
        pkt = b"\xc0\x00\x01\x01" + seq_num.to_bytes(3, "little")
        self.sock.sendto(pkt, addr)

    def _send_batch(self, addr, packets, ordered=True):
        batch = b""
        for pid, payload in packets:
            inner = bytes([pid]) + payload
            batch += self._encode_varint(len(inner)) + inner
        compressed = b"\xfe" + zlib.compress(batch, 1)
        self._send_frame_set(addr, compressed, ordered=ordered)

    def _decode_batch(self, data):
        raw = zlib.decompress(data)
        packets = []
        offset = 0
        while offset < len(raw):
            length, offset = self._decode_varint(raw, offset)
            inner = raw[offset:offset + length]
            offset += length
            pid = inner[0]
            packets.append((pid, inner[1:]))
        return packets

    def _send_frame_set(self, addr, payload, ordered=True):
        sess = self.sessions.setdefault(addr, {})
        mtu = sess.get("mtu", 1400)
        max_payload = mtu - 60
        buf = sess.setdefault("sent_packets", {})

        # 0x60 = RELIABLE_ORDERED (3), 0x40 = RELIABLE (2)
        base_flag = 0x60 if ordered else 0x40

        if len(payload) <= max_payload:
            seq = sess.get("seq", 0)
            rel_idx = sess.get("rel_idx", 0)
            sess["seq"] = seq + 1
            sess["rel_idx"] = rel_idx + 1

            frame = bytearray([base_flag])
            frame += struct.pack(">H", len(payload) * 8)
            frame += rel_idx.to_bytes(3, "little")
            if ordered:
                ord_idx = sess.get("ord_idx", 0)
                sess["ord_idx"] = ord_idx + 1
                frame += ord_idx.to_bytes(3, "little") + b"\x00"
            frame += payload

            pkt = b"\x84" + seq.to_bytes(3, "little") + bytes(frame)
            buf[seq] = pkt
            sess.setdefault("unacked", {})[seq] = (time.time(), pkt)
            if len(buf) > 8192:
                buf.pop(next(iter(buf)))
            self.sock.sendto(pkt, addr)
            return

        chunks = [payload[i:i + max_payload] for i in range(0, len(payload), max_payload)]
        split_count = len(chunks)
        split_id = sess.get("split_id", 0) & 0xFFFF
        sess["split_id"] = split_id + 1

        ord_bytes = b""
        if ordered:
            ord_idx = sess.get("ord_idx", 0)
            sess["ord_idx"] = ord_idx + 1
            ord_bytes = ord_idx.to_bytes(3, "little") + b"\x00"

        # 0x70 = RELIABLE_ORDERED | SPLIT, 0x50 = RELIABLE | SPLIT
        split_flag = base_flag | 0x10

        for split_index, chunk in enumerate(chunks):
            seq = sess.get("seq", 0)
            rel_idx = sess.get("rel_idx", 0)
            sess["seq"] = seq + 1
            sess["rel_idx"] = rel_idx + 1

            frame = bytearray([split_flag])
            frame += struct.pack(">H", len(chunk) * 8)
            frame += rel_idx.to_bytes(3, "little")
            frame += ord_bytes
            frame += struct.pack(">I", split_count)
            frame += struct.pack(">H", split_id)
            frame += struct.pack(">I", split_index)
            frame += chunk

            pkt = b"\x84" + seq.to_bytes(3, "little") + bytes(frame)
            buf[seq] = pkt
            sess.setdefault("unacked", {})[seq] = (time.time(), pkt)
            if len(buf) > 8192:
                buf.pop(next(iter(buf)))
            self.sock.sendto(pkt, addr)


    def _handle(self, data, addr):
        if len(data) < 1:
            return
        if addr in self.sessions:
            self.sessions[addr]["last_seen"] = time.time()

        packet_id = data[0]

        if 0x80 <= packet_id <= 0x8F:
            self._handle_frame_set(data, addr)
        elif packet_id in (0xC0, 0xA0):
            return
        elif packet_id == 0x01:
            self._handle_unconnected_ping(data, addr)
        elif packet_id == 0x05:
            self._handle_open_connection_request_1(data, addr)
        elif packet_id == 0x07:
            self._handle_open_connection_request_2(data, addr)
        elif packet_id == 0xC0:
            self._handle_ack(data, addr)
        elif packet_id == 0xA0:
            self._handle_nack(data, addr)
        else:
            self.logger.info(f"RAW packet id=0x{packet_id:02x} len={len(data)} from {addr}")
    
    def _handle_ack(self, data, addr):
        sess = self.sessions.get(addr)
        if not sess or len(data) < 4:
            return
        unacked = sess.get("unacked")
        if not unacked:
            return
        count = struct.unpack(">H", data[1:3])[0]
        offset = 3
        for _ in range(count):
            if offset >= len(data):
                break
            single = data[offset] == 1
            offset += 1
            if single and offset + 3 <= len(data):
                seq = int.from_bytes(data[offset:offset + 3], "little")
                offset += 3
                unacked.pop(seq, None)
            elif not single and offset + 6 <= len(data):
                start = int.from_bytes(data[offset:offset + 3], "little")
                end = int.from_bytes(data[offset + 3:offset + 6], "little")
                offset += 6
                for seq in range(start, end + 1):
                    unacked.pop(seq, None)

    def _handle_frame_set(self, data, addr):
        if len(data) < 4:
            return
        seq_num = int.from_bytes(data[1:4], "little")
        self._send_ack(addr, seq_num)

        offset = 4
        while offset + 3 <= len(data):
            flags = data[offset]
            offset += 1
            reliability = (flags & 0xE0) >> 5
            has_split = (flags & 0x10) != 0

            length_bits = struct.unpack(">H", data[offset:offset + 2])[0]
            offset += 2
            byte_len = (length_bits + 7) // 8

            if reliability in (2, 3, 4, 6, 7):
                offset += 3
            if reliability in (1, 4):
                offset += 3
            if reliability in (1, 3, 4, 7):
                offset += 4

            split_count = split_id = split_index = 0
            if has_split:
                if offset + 10 > len(data):
                    break
                split_count = struct.unpack(">I", data[offset:offset + 4])[0]
                split_id = struct.unpack(">H", data[offset + 4:offset + 6])[0]
                split_index = struct.unpack(">I", data[offset + 6:offset + 10])[0]
                offset += 10

            if offset + byte_len > len(data):
                break

            payload = data[offset:offset + byte_len]
            offset += byte_len

            if not payload:
                continue

            if has_split:
                sess = self.sessions.setdefault(addr, {})
                splits = sess.setdefault("splits", {})
                entry = splits.setdefault(split_id, {"count": split_count, "parts": {}})
                entry["parts"][split_index] = payload
                if len(entry["parts"]) < entry["count"]:
                    continue
                payload = b"".join(entry["parts"][i] for i in range(entry["count"]))
                del splits[split_id]

            self._process_inner_raknet(payload, addr)

    def _handle_nack(self, data, addr):
        sess = self.sessions.get(addr)
        if not sess or len(data) < 4:
            return
        buf = sess.get("sent_packets", {})
        count = struct.unpack(">H", data[1:3])[0]
        offset = 3
        for _ in range(count):
            if offset >= len(data):
                break
            single = data[offset] == 1
            offset += 1
            if single and offset + 3 <= len(data):
                seq = int.from_bytes(data[offset:offset + 3], "little")
                offset += 3
                if seq in buf:
                    self.sock.sendto(buf[seq], addr)
            elif not single and offset + 6 <= len(data):
                start = int.from_bytes(data[offset:offset + 3], "little")
                end = int.from_bytes(data[offset + 3:offset + 6], "little")
                offset += 6
                for seq in range(start, end + 1):
                    if seq in buf:
                        self.sock.sendto(buf[seq], addr)

    def _process_inner_raknet(self, payload, addr):
        inner_id = payload[0]
        if inner_id == 0x00 and len(payload) >= 9:
            ping_time = payload[1:9]
            pong_time = struct.pack(">Q", int(time.time() * 1000))
            self._send_frame_set(addr, b"\x03" + ping_time + pong_time)
        elif inner_id == 0x03:
            pass
        elif inner_id == 0x09:
            self._handle_connection_request(payload, addr)
        elif inner_id == 0x13:
            self._handle_new_incoming_connection(payload, addr)
        elif inner_id == 0x15:
            self._remove_session(addr)
        elif inner_id == 0xFE:
            self._handle_bedrock(payload[1:], addr)
        else:
            self.logger.info(f"Inner RakNet packet 0x{inner_id:02x} len={len(payload)}")

    def _handle_bedrock(self, data, addr):
        if len(data) < 1:
            return
        try:
            packets = self._decode_batch(data)
            for pid, payload in packets:
                self._handle_bedrock_packet(pid, payload, addr)
        except Exception as e:
            self.logger.error(f"Bedrock batch decode error: {e} (first byte=0x{data[0]:02x}, len={len(data)})")

    def _handle_bedrock_packet(self, pid, payload, addr):
        from ..mcpe.protocol.LoginPacket import LoginPacket
        from ...inventory.Inventory import Inventory
        from ...inventory.CreativeItems import get_creative_slots
        from ..mcpe.protocol.ContainerSetContentPacket import ContainerSetContentPacket
        from ..mcpe.protocol.PlayStatusPacket import PlayStatusPacket
        from ..mcpe.protocol.ResourcePacksInfoPacket import ResourcePacksInfoPacket
        from ..mcpe.protocol.ResourcePackStackPacket import ResourcePackStackPacket
        from ..mcpe.protocol.ResourcePackClientResponsePacket import ResourcePackClientResponsePacket
        from ..mcpe.protocol.StartGamePacket import StartGamePacket
        from ..mcpe.protocol.PlayerListPacket import PlayerListPacket
        from ..mcpe.protocol.AddPlayerPacket import AddPlayerPacket
        from ..mcpe.protocol.RequestChunkRadiusPacket import RequestChunkRadiusPacket
        from ..mcpe.protocol.MovePlayerPacket import MovePlayerPacket
        from ..mcpe.protocol.TextPacket import TextPacket
        from ..mcpe.protocol.SetDifficultyPacket import SetDifficultyPacket
        from ..mcpe.protocol.PlayerActionPacket import PlayerActionPacket
        from ..mcpe.protocol.DisconnectPacket import DisconnectPacket
        from ..mcpe.protocol import ProtocolInfo

        if pid == ProtocolInfo.LOGIN_PACKET:
            pkt = LoginPacket()
            pkt._raw = payload
            try:
                pkt.decode()
            except Exception as e:
                self.logger.error(f"LoginPacket decode error: {e}")
                return
            self.logger.info(f"LoginPacket protocol={pkt.protocol} from {addr}")
            if pkt.protocol not in ProtocolInfo.ACCEPTED_PROTOCOLS:
                resp = PlayStatusPacket(PlayStatusPacket.LOGIN_FAILED_SERVER_OLD)
                resp.encode()
                self._send_batch(addr, [(resp.pid(), resp._raw)])
                return

            sess = self.sessions.setdefault(addr, {})
            sess["uuid"] = uuid_lib.uuid4().bytes
            sess["username"] = pkt.username or f"Player_{addr[1]}"
            sess["inventory"] = Inventory(36)
            sess["spawned"] = False

            resp = PlayStatusPacket(PlayStatusPacket.LOGIN_SUCCESS)
            resp.encode()
            rpi = ResourcePacksInfoPacket()
            rpi.encode()
            self._send_batch(addr, [
                (resp.pid(), resp._raw),
                (rpi.pid(), rpi._raw),
            ])
            self.logger.info(f"Sent login sequence to {addr}")

        elif pid == ProtocolInfo.RESOURCE_PACK_CLIENT_RESPONSE_PACKET:
            pkt = ResourcePackClientResponsePacket()
            pkt._raw = payload
            try:
                pkt.decode()
            except Exception as e:
                self.logger.error(f"ResourcePackClientResponse decode error: {e}")
                return
            self.logger.info(f"ResourcePackClientResponse status={pkt.status} from {addr}")

            if pkt.status == ResourcePackClientResponsePacket.STATUS_HAVE_ALL_PACKS:
                rps = ResourcePackStackPacket()
                rps.encode()
                self._send_batch(addr, [(rps.pid(), rps._raw)])
                self.logger.info(f"Sent ResourcePackStack to {addr}")

            elif pkt.status == ResourcePackClientResponsePacket.STATUS_COMPLETED:
                try:
                    sess = self.sessions.get(addr)
                    if not sess or sess.get("spawned"):
                        return
                    sess["spawned"] = True

                    # 1. СНАЧАЛА отправляем StartGamePacket и PlayerListPacket!
                    sg = StartGamePacket()
                    sg.encode()

                    pl = PlayerListPacket()
                    pl.type = PlayerListPacket.TYPE_ADD
                    pl.players = [{
                        "uuid": sess["uuid"],
                        "entity_unique_id": 1,
                        "username": sess["username"],
                        "skin_id": "",
                        "skin_data": "",
                    }]
                    pl.encode()

                    self._send_batch(addr, [
                        (sg.pid(), sg._raw),
                        (pl.pid(), pl._raw),
                    ])

                    # 2. ТЕПЕРЬ (после StartGamePacket) отправляем инвентарь игрока, креатив и настройки!
                    from ..mcpe.protocol.ContainerSetContentPacket import ContainerSetContentPacket
                    from ...inventory.CreativeItems import get_creative_slots
                    from ..mcpe.protocol.CommandPackets import SetCommandsEnabledPacket

                    sd = SetDifficultyPacket(SetDifficultyPacket.DIFFICULTY_NORMAL)
                    sd.encode()

                    sce = SetCommandsEnabledPacket(True)
                    sce.encode()

                    inv = sess.get("inventory")
                    if inv is None:
                        inv = Inventory(36)
                        sess["inventory"] = inv

                    player_data = self.world_storage.load_player_data(sess["username"])
                    inv.from_list(player_data.get("inventory", []))

                    inv_pkt = ContainerSetContentPacket(ContainerSetContentPacket.WINDOW_ID_PLAYER)
                    inv_pkt.eid = 1
                    inv_pkt.slots = inv.to_network_slots()
                    inv_pkt.hotbar_slots = [0, 1, 2, 3, 4, 5, 6, 7, 8]
                    inv_pkt.encode()

                    creative_pkt = ContainerSetContentPacket(ContainerSetContentPacket.WINDOW_ID_CREATIVE)
                    creative_pkt.eid = 1
                    creative_pkt.slots = get_creative_slots()
                    creative_pkt.hotbar_slots = []
                    creative_pkt.encode()

                    self._send_batch(addr, [
                        (sd.pid(), sd._raw),
                        (sce.pid(), sce._raw),
                        (inv_pkt.pid(), inv_pkt._raw),
                        (creative_pkt.pid(), creative_pkt._raw),
                    ])

                    # 3. Уведомляем остальных игроков
                    ap = AddPlayerPacket()
                    ap.uuid = sess["uuid"]
                    ap.username = sess["username"]
                    ap.encode()
                    for other_addr, other_sess in self.sessions.items():
                        if other_addr == addr or other_sess.get("state") != "HANDSHAKE_DONE":
                            continue
                        self._send_batch(other_addr, [
                            (pl.pid(), pl._raw),
                            (ap.pid(), ap._raw),
                        ])

                    self.logger.info(f"Sent StartGame + PlayerList + Creative + SetDifficulty to {addr}")

                    event = PlayerJoinEvent(addr, sess["username"])
                    self.server.event_bus.call(event)
                except Exception:
                    self.logger.error(f"Error in spawn sequence: {traceback.format_exc()}")


            elif pid == ProtocolInfo.COMMAND_STEP_PACKET:
                from ..mcpe.protocol.CommandPackets import CommandStepPacket
                from ...command.PlayerSender import PlayerSender
                pkt = CommandStepPacket()
                pkt._raw = payload
                try:
                    pkt.decode()
                except Exception as e:
                    self.logger.error(f"CommandStep decode error: {e}")
                    return
                cmd_line = "/" + pkt.command
                if isinstance(pkt.input_json, dict):
                    for val in pkt.input_json.values():
                        if val is not None:
                            cmd_line += f" {val}"
                elif isinstance(pkt.input_json, list):
                    for val in pkt.input_json:
                        if val is not None:
                            cmd_line += f" {val}"
                sender = PlayerSender(self.server, addr)
                self.server.command_manager.dispatch(sender, cmd_line)

        elif pid == ProtocolInfo.REMOVE_BLOCK_PACKET:
            from ..mcpe.protocol.RemoveBlockPacket import RemoveBlockPacket
            pkt = RemoveBlockPacket()
            pkt._raw = payload
            try:
                pkt.decode()
            except Exception as e:
                self.logger.error(f"RemoveBlock decode error: {e}")
                return
            self._break_block_at(addr, int(pkt.position.x), int(pkt.position.y), int(pkt.position.z))

        elif pid == ProtocolInfo.REQUEST_CHUNK_RADIUS_PACKET:
            pkt = RequestChunkRadiusPacket()
            pkt._raw = payload
            try:
                pkt.decode()
            except Exception as e:
                self.logger.error(f"RequestChunkRadius decode error: {e}")
                return
            self.logger.info(f"Client requested chunk radius {pkt.radius} from {addr}")
            if addr in self.sessions:
                self.sessions[addr]["view_distance"] = max(2, min(pkt.radius, 12))
            self.server.load_monitor.measure("chunk_send", self._send_chunk, addr, pkt.radius)

        elif pid == ProtocolInfo.TEXT_PACKET:
            pkt = TextPacket()
            pkt._raw = payload
            try:
                pkt.decode()
            except Exception as e:
                self.logger.error(f"TextPacket decode error: {e}")
                return
            self.logger.info(f"Text from {addr}: {pkt.message}")
            self.server.load_monitor.measure("chat_handle", self._handle_chat, addr, pkt)

        elif pid == ProtocolInfo.CONTAINER_SET_SLOT_PACKET:
            from ..mcpe.protocol.ContainerSetSlotPacket import ContainerSetSlotPacket
            pkt = ContainerSetSlotPacket()
            pkt._raw = payload
            try:
                pkt.decode()
            except Exception as e:
                self.logger.error(f"ContainerSetSlot decode error: {e}")
                return
            inv = self.sessions[addr].get("inventory")
            if inv and pkt.window_id == 0 and 0 <= pkt.slot < 36:
                item_id, damage, count, nbt = pkt.item
                if item_id <= 0 or count <= 0:
                    inv.set_item(pkt.slot, None)
                else:
                    inv.set_item(pkt.slot, {"id": item_id, "damage": damage, "count": count, "nbt": nbt})
                
        elif pid == ProtocolInfo.CONTAINER_SET_CONTENT_PACKET:
            pkt = ContainerSetContentPacket()
            pkt._raw = payload
            try:
                pkt.decode()
            except Exception as e:
                self.logger.error(f"ContainerSetContent decode error: {e}")
                return
            sess = self.sessions.get(addr)
            inv = sess.get("inventory") if sess else None
            if inv and pkt.window_id == ContainerSetContentPacket.WINDOW_ID_PLAYER:
                for slot_idx in range(min(36, len(pkt.slots))):
                    item_id, damage, count, nbt = pkt.slots[slot_idx]
                    if item_id <= 0 or count <= 0:
                        inv.set_item(slot_idx, None)
                    else:
                        inv.set_item(slot_idx, {
                            "id": item_id,
                            "damage": damage,
                            "count": count,
                            "nbt": nbt,
                        })

        elif pid == ProtocolInfo.MOB_EQUIPMENT_PACKET:
            from ..mcpe.protocol.MobEquipmentPacket import MobEquipmentPacket
            pkt = MobEquipmentPacket()
            pkt._raw = payload
            try:
                pkt.decode()
            except Exception as e:
                self.logger.error(f"MobEquipment decode error: {e}")
                return
            sess = self.sessions.get(addr)
            if sess and pkt.window_id == 0:
                sess["held_slot"] = pkt.selected_slot
                item_id, damage, count, nbt = pkt.item
                sess["held_item"] = {"id": item_id, "damage": damage, "count": count, "nbt": nbt} if item_id > 0 else None

        elif pid == ProtocolInfo.MOVE_PLAYER_PACKET:
            pkt = MovePlayerPacket()
            pkt._raw = payload
            try:
                pkt.decode()
            except Exception as e:
                self.logger.error(f"MovePlayer decode error: {e}")
                return
            self.server.load_monitor.measure("move_broadcast", self._broadcast_move, addr, pkt)

        elif pid == ProtocolInfo.PLAYER_ACTION_PACKET:
            pkt = PlayerActionPacket()
            pkt._raw = payload
            try:
                pkt.decode()
            except Exception as e:
                self.logger.error(f"PlayerAction decode error: {e}")
                return
            self.server.load_monitor.measure("block_action", self._handle_block_action, addr, pkt)

        elif pid == ProtocolInfo.DISCONNECT_PACKET:
            pkt = DisconnectPacket()
            pkt._raw = payload
            try:
                pkt.decode()
            except Exception as e:
                self.logger.error(f"DisconnectPacket decode error: {e}")
                return
            self.logger.info(f"Disconnect from {addr}: reason={pkt.reason} message={pkt.message}")
            self._remove_session(addr)

        elif pid in (0x21, 0x2C, 0x31, 0x39):  # частые клиентские пакеты (движение/взмах рукой/ввод)
            pass

        else:
            self.logger.debug(f"Bedrock packet 0x{pid:02x} from {addr}")

    def preload_spawn_chunks(self, radius=4):
        coords = [(cx, cz) for cx in range(-radius, radius + 1) for cz in range(-radius, radius + 1)]
        total = len(coords)
        self.logger.info(f"Generating spawn chunks (radius {radius}, total {total})...")
        to_generate = []
        for cx, cz in coords:
            key = (cx, cz)
            extra = self.world_storage.load_chunk(0, cx, cz)
            if extra is not None:
                self.chunks[key] = extra
            else:
                to_generate.append((cx, cz))

        if not to_generate:
            # Прогреваем воркеры gen_pool в фоне, чтобы при входе игрока не было задержки на запуск процессов Windows
            self.gen_pool.submit(_init_worker)
            self.logger.info("All spawn chunks loaded from disk.")
            return

        seed = self.generator.seed
        dimension = self.generator.dimension
        futures = [
            self.gen_pool.submit(_generate_chunk_worker, seed, dimension, cx, cz)
            for cx, cz in to_generate
        ]
        done = 0
        for fut in futures:
            cx, cz, payload, comp = fut.result()
            self.world_storage.save_chunk(0, cx, cz, payload)
            self.chunks[(cx, cz)] = payload
            self.compressed_chunks[(cx, cz)] = comp
            done += 1
            if done % max(1, total // 10) == 0 or done == total:
                self.logger.info(f"  Generating world... {done}/{total} ({done * 100 // total}%)")
        self.logger.info("World generated!")

    def _send_chunk(self, addr, radius):
        from ..mcpe.protocol.ChunkRadiusUpdatedPacket import ChunkRadiusUpdatedPacket
        from ..mcpe.protocol.PlayStatusPacket import PlayStatusPacket
        from ..mcpe.protocol.LevelChunkPacket import LevelChunkPacket, make_chunk_payload_from_generator

        view_dist = max(2, min(radius, 8))
        resp = ChunkRadiusUpdatedPacket(view_dist)
        resp.encode()
        self._send_batch(addr, [(resp.pid(), resp._raw)])

        sess = self.sessions.get(addr)
        if not sess:
            return
        sess["view_distance"] = view_dist
        sess["last_chunk"] = (0, 0)
        sent = sess.setdefault("sent_chunks", set())

        # 1. Мгновенно отправляем всего 9 чанков (3x3) прямо под игроком — без переполнения UDP
        for cx in range(-1, 2):
            for cz in range(-1, 2):
                key = (cx, cz)
                sent.add(key)
                comp = self.compressed_chunks.get(key)
                if comp is None:
                    extra = self.chunks.get(key)
                    if extra is None:
                        extra = make_chunk_payload_from_generator(self.generator, cx, cz, 6)
                        self.chunks[key] = extra
                    pkt = LevelChunkPacket()
                    pkt.chunk_x = cx
                    pkt.chunk_z = cz
                    pkt.extra_payload = extra
                    pkt.encode()
                    inner = bytes([pkt.pid()]) + pkt._raw
                    batch = self._encode_varint(len(inner)) + inner
                    comp = b"\xfe" + zlib.compress(batch, 1)
                    self.compressed_chunks[key] = comp
                self._send_frame_set(addr, comp, ordered=False)

        # 2. Сразу спавним игрока
        spawn = PlayStatusPacket(PlayStatusPacket.PLAYER_SPAWN)
        spawn.encode()
        self._send_batch(addr, [(spawn.pid(), spawn._raw)])

        # 3. Отправляем содержимое инвентаря и хотбара (по спецификации MCPE 1.1.5 / протокол 113)
        inv = sess.get("inventory")
        if inv is not None:
            from ..mcpe.protocol.ContainerSetContentPacket import ContainerSetContentPacket
            from ..mcpe.protocol.ContainerSetSlotPacket import ContainerSetSlotPacket
            from ..mcpe.protocol.MobEquipmentPacket import MobEquipmentPacket

            net_slots = inv.to_network_slots()

            # Основной инвентарь (window_id = 0): в MCPE 1.1.5 ссылки на хотбар идут со сдвигом +9
            inv_pkt = ContainerSetContentPacket(ContainerSetContentPacket.WINDOW_ID_PLAYER)
            inv_pkt.eid = 1
            inv_pkt.slots = net_slots
            inv_pkt.hotbar_slots = [i + 9 for i in range(9)]
            inv_pkt.encode()

            # Отдельный пакет хотбара (window_id = 0x7A / 122) — именно он мгновенно рисует предметы внизу экрана!
            hotbar_pkt = ContainerSetContentPacket(ContainerSetContentPacket.WINDOW_ID_HOTBAR)
            hotbar_pkt.eid = 1
            hotbar_pkt.slots = net_slots[:9]
            hotbar_pkt.hotbar_slots = []
            hotbar_pkt.encode()

            inv_batch = [
                (inv_pkt.pid(), inv_pkt._raw),
                (hotbar_pkt.pid(), hotbar_pkt._raw),
            ]

            # Дублируем непустые слоты хотбара (0..8) с правильными полями твоего ContainerSetSlotPacket
            for slot_idx in range(9):
                item = inv.get_item(slot_idx)
                if item:
                    sp = ContainerSetSlotPacket()
                    sp.window_id = 0
                    sp.slot = slot_idx
                    sp.hotbar_slot = slot_idx
                    sp.item = (
                        int(item["id"]),
                        int(item.get("damage", 0)),
                        int(item.get("count", 1)),
                        item.get("nbt", b""),
                    )
                    sp.select_slot = 0
                    sp.encode()
                    inv_batch.append((sp.pid(), sp._raw))

            # Выбранный предмет в руке
            held_slot = sess.get("held_slot", 0)
            held_item = inv.get_item(held_slot)
            eq = MobEquipmentPacket()
            eq.entity_runtime_id = 1
            eq.item = (
                int(held_item["id"]),
                int(held_item.get("damage", 0)),
                int(held_item.get("count", 1)),
                held_item.get("nbt", b""),
            ) if held_item else (0, 0, 0, b"")
            eq.slot = held_slot
            eq.selected_slot = held_slot
            eq.window_id = 0
            eq.encode()
            inv_batch.append((eq.pid(), eq._raw))

            self._send_batch(addr, inv_batch)

        # 3. Остальные чанки до полного радиуса (view_dist) догружаем плавно в фоне
        self._send_chunks_around(addr, 0, 0, radius=view_dist)



    def _broadcast_move(self, addr, pkt):
        import math
        from ..mcpe.protocol.MovePlayerPacket import MovePlayerPacket

        if (
            math.isnan(pkt.position.x) or math.isnan(pkt.position.y) or math.isnan(pkt.position.z)
            or math.isinf(pkt.position.x) or math.isinf(pkt.position.y) or math.isinf(pkt.position.z)
        ):
            return

        cx = math.floor(pkt.position.x / 16)
        cz = math.floor(pkt.position.z / 16)

        sess = self.sessions.get(addr)
        
        if sess:
            sess["position"] = pkt.position
            sess["yaw"] = pkt.yaw
            sess["pitch"] = pkt.pitch
            if sess.get("last_chunk") != (cx, cz):
                sess["last_chunk"] = (cx, cz)
                self._send_chunks_around(addr, cx, cz)

        if sess and sess.get("last_chunk") != (cx, cz):
            sess["last_chunk"] = (cx, cz)
            self._send_chunks_around(addr, cx, cz)

        event = PlayerMoveEvent(addr, pkt.position, pkt.yaw, pkt.pitch)
        self.server.event_bus.call(event)
        if event.is_cancelled():
            return
        for other_addr, other_sess in self.sessions.items():
            if other_addr == addr or other_sess.get("state") != "HANDSHAKE_DONE":
                continue
            out = MovePlayerPacket()
            out.entity_runtime_id = 1
            out.position = pkt.position
            out.pitch = pkt.pitch
            out.yaw = pkt.yaw
            out.head_yaw = pkt.head_yaw
            out.mode = pkt.mode
            out.on_ground = pkt.on_ground
            out.encode()
            self._send_batch(other_addr, [(out.pid(), out._raw)])

    def _send_chunks_around(self, addr, center_cx, center_cz, radius=None):
        sess = self.sessions.get(addr)
        if not sess:
            return
        if radius is None:
            radius = sess.get("view_distance", 8)

        sent = sess.setdefault("sent_chunks", set())
        queue = sess.setdefault("chunk_queue", [])
        queued_set = set(queue)
        r_sq = radius * radius

        # Выгружаем из памяти сессии чанки, ушедшие далеко за спину
        unload_dist_sq = (radius + 2) ** 2
        for (scx, scz) in list(sent):
            if (scx - center_cx) ** 2 + (scz - center_cz) ** 2 > unload_dist_sq:
                sent.discard((scx, scz))

        coords = []
        for dx in range(-radius, radius + 1):
            for dz in range(-radius, radius + 1):
                dist_sq = dx * dx + dz * dz
                if dist_sq > r_sq:
                    continue
                cx = center_cx + dx
                cz = center_cz + dz
                key = (cx, cz)
                if key not in sent and key not in queued_set:
                    sent.add(key)
                    coords.append((dist_sq, cx, cz))

        coords.sort()
        for _, cx, cz in coords:
            key = (cx, cz)
            if key not in self.chunks and key not in self.generating:
                self.generating[key] = self.gen_pool.submit(
                    _generate_chunk_worker, self.generator.seed, self.generator.dimension, cx, cz
                )
            queue.append(key)

    def _send_single_chunk(self, addr, cx, cz):
        from ..mcpe.protocol.LevelChunkPacket import LevelChunkPacket
        key = (cx, cz)
        extra = self.chunks.get(key)
        if extra is None:
            extra = self.world_storage.load_chunk(0, cx, cz)
            if extra is not None:
                self.chunks[key] = extra

        if extra is None:
            fut = self.generating.get(key)
            if fut is None:
                fut = self.gen_pool.submit(
                    _generate_chunk_worker, self.generator.seed, self.generator.dimension, cx, cz
                )
                self.generating[key] = fut
                sess = self.sessions.get(addr)
                if sess:
                    sess.setdefault("chunk_queue", []).append(key)
                return
            elif fut.done():
                _, _, extra = fut.result()
                del self.generating[key]
                self.chunks[key] = extra
                self.world_storage.save_chunk(0, cx, cz, extra)
            else:
                sess = self.sessions.get(addr)
                if sess:
                    sess.setdefault("chunk_queue", []).append(key)
                return

        chunk = LevelChunkPacket()
        chunk.chunk_x = cx
        chunk.chunk_z = cz
        chunk.extra_payload = extra
        chunk.encode()
        self._send_batch(addr, [(chunk.pid(), chunk._raw)])

    def _handle_inventory_normal(self, addr, pkt):
        inv = self.sessions[addr].get("inventory")
        if inv is None or not pkt.actions:
            return
        action = pkt.actions[0]
        slot = action["hotbar_slot"]
        item_id = action["item_id"]
        damage = action["item_damage"]
        count = action["item_count"]

        if item_id == 0 or count == 0:
            inv.set_item(slot, None)
            self._send_slot(addr, slot, 0, 0, 0, b"")
        else:
            item = {"id": item_id, "damage": damage, "count": count, "nbt": action["item_nbt"]}
            inv.set_item(slot, item)
            self._send_slot(addr, slot, item_id, damage, count, action["item_nbt"])

    def _send_slot(self, addr, slot, item_id, damage, count, nbt):
        from ..mcpe.protocol.ContainerSetSlotPacket import ContainerSetSlotPacket
        pkt = ContainerSetSlotPacket(ContainerSetSlotPacket.WINDOW_ID_PLAYER)
        pkt.slot = slot
        pkt.item_id = item_id
        pkt.item_damage = damage
        pkt.item_count = count
        pkt.item_nbt = nbt
        pkt.encode()
        self._send_batch(addr, [(pkt.pid(), pkt._raw)])

    def _handle_chat(self, addr, pkt):
        from ..mcpe.protocol.TextPacket import TextPacket
        from ...command.PlayerSender import PlayerSender
        sess = self.sessions.get(addr, {})
        msg = pkt.message
        if msg.startswith("./"):
            msg = msg[1:]

        event = ChatEvent(addr, sess.get("username", "?"), msg)
        self.server.event_bus.call(event)
        if event.is_cancelled():
            return
        msg = event.message
        sender = PlayerSender(self.server, addr)
        if self.server.command_manager.dispatch(sender, msg):
            return
        resp = TextPacket()
        resp.type = TextPacket.TYPE_RAW
        resp.message = f"<{sess.get('username', '?')}> {msg}"
        resp.encode()
        for other_addr, other_sess in self.sessions.items():
            if other_sess.get("state") == "HANDSHAKE_DONE":
                self._send_batch(other_addr, [(resp.pid(), resp._raw)])

    def _break_block_at(self, addr, bx, by, bz):
        from ..mcpe.protocol.UpdateBlockPacket import UpdateBlockPacket
        from ..mcpe.protocol.LevelEventPacket import LevelEventPacket
        from ..mcpe.protocol.LevelChunkPacket import get_block_from_payload, set_block_in_payload
        from ...math.Vector3 import Vector3

        pos = Vector3(bx, by, bz)
        event = BlockBreakEvent(addr, pos, 1)
        self.server.event_bus.call(event)
        if event.is_cancelled():
            return

        cx, cz = bx >> 4, bz >> 4
        lx, lz = bx & 15, bz & 15
        key = (cx, cz)

        # 1. Читаем старый блок из чанка до удаления
        extra = self.chunks.get(key)
        old_id, old_meta = get_block_from_payload(extra, lx, by, lz)
        if old_id == 0:
            old_id = self.generator.get_block(bx, by, bz)

        # 2. Заменяем на воздух в чанке и сбрасываем кэш сжатого чанка
        if extra is not None:
            extra = set_block_in_payload(extra, lx, by, lz, 0, 0)
            self.chunks[key] = extra
            self.compressed_chunks.pop(key, None)
            self.world_storage.save_chunk(0, cx, cz, extra)

        # 3. Пакет партиклов разрушения и звука блока
        ev_pkt = LevelEventPacket(
            evid=LevelEventPacket.EVENT_PARTICLE_DESTROY,
            x=bx + 0.5,
            y=by + 0.5,
            z=bz + 0.5,
            data=(old_id | (old_meta << 8)),
        )
        ev_pkt.encode()

        # 4. Обновление блока для всех игроков
        ub = UpdateBlockPacket()
        ub.position = pos
        ub.block_id = 0
        ub.block_data = 0
        ub.flags = UpdateBlockPacket.FLAG_NETWORK
        ub.encode()

        for other_addr, other_sess in self.sessions.items():
            if other_sess.get("state") == "HANDSHAKE_DONE":
                self._send_batch(other_addr, [
                    (ub.pid(), ub._raw),
                    (ev_pkt.pid(), ev_pkt._raw),
                ])

    def _handle_block_action(self, addr, pkt):
        from ..mcpe.protocol.PlayerActionPacket import PlayerActionPacket
        from ..mcpe.protocol.UpdateBlockPacket import UpdateBlockPacket
        from ..mcpe.protocol.LevelEventPacket import LevelEventPacket
        from ..mcpe.protocol.LevelChunkPacket import get_block_from_payload, set_block_in_payload
        from ...math.Vector3 import Vector3

        if pkt.action == PlayerActionPacket.ACTION_STOP_BREAK:
            
            bx, by, bz = int(pkt.position.x), int(pkt.position.y), int(pkt.position.z)
            
            if bx == 0 and by == 0 and bz == 0:
                return
            self._break_block_at(addr, bx, by, bz)

            event = BlockBreakEvent(addr, pkt.position, 1)
            self.server.event_bus.call(event)
            if event.is_cancelled():
                return

            cx, cz = bx >> 4, bz >> 4
            lx, lz = bx & 15, bz & 15
            key = (cx, cz)

            # 1. Сначала узнаём, какой блок стоял в этих координатах ДО удаления
            extra = self.chunks.get(key)
            old_id, old_meta = get_block_from_payload(extra, lx, by, lz)
            if old_id == 0:
                old_id = self.generator.get_block(bx, by, bz)

            # 2. Заменяем блок на воздух (0) в чанке и сохраняем
            if extra is not None:
                extra = set_block_in_payload(extra, lx, by, lz, 0, 0)
                self.chunks[key] = extra
                self.compressed_chunks.pop(key, None)
                self.world_storage.save_chunk(0, cx, cz, extra)

            # 3. Создаём пакет партиклов разрушения и звука блока
            ev_pkt = LevelEventPacket(
                evid=LevelEventPacket.EVENT_PARTICLE_DESTROY,
                x=bx + 0.5,
                y=by + 0.5,
                z=bz + 0.5,
                data=(old_id | (old_meta << 8)),
            )
            ev_pkt.encode()

            # 4. Обновляем блок и рассылаем партиклы всем игрокам
            ub = UpdateBlockPacket()
            ub.position = Vector3(bx, by, bz)
            ub.block_id = 0
            ub.block_data = 0
            ub.flags = UpdateBlockPacket.FLAG_NETWORK
            ub.encode()

            for other_addr, other_sess in self.sessions.items():
                if other_sess.get("state") == "HANDSHAKE_DONE":
                    self._send_batch(other_addr, [
                        (ub.pid(), ub._raw),
                        (ev_pkt.pid(), ev_pkt._raw),
                    ])

    def _remove_session(self, addr):
        if addr not in self.sessions:
            return
        from ..mcpe.protocol.PlayerListPacket import PlayerListPacket
        sess = self.sessions[addr]
        event = PlayerQuitEvent(addr, sess.get("username", "?"))
        self.server.event_bus.call(event)
        pl = PlayerListPacket()
        pl.type = PlayerListPacket.TYPE_REMOVE
        pl.players = [{
            "uuid": sess.get("uuid", b"\x00" * 16),
            "entity_unique_id": 1,
            "username": sess.get("username", "Player"),
            "skin_id": "",
            "skin_data": "",
        }]
        pl.encode()
        for other_addr, other_sess in self.sessions.items():
            if other_addr == addr or other_sess.get("state") != "HANDSHAKE_DONE":
                continue
            self._send_batch(other_addr, [(pl.pid(), pl._raw)])
        self._save_session_player(sess)
        del self.sessions[addr]
        self.logger.info(f"Session removed for {addr}")

    def _handle_unconnected_ping(self, data, addr):
        if len(data) < 33:
            return
        client_alive_time = data[1:9]
        motd = self._build_motd()
        motd_bytes = motd.encode("utf-8")
        response = (
            b"\x1c"
            + client_alive_time
            + struct.pack(">Q", self.server_guid)
            + MAGIC
            + struct.pack(">H", len(motd_bytes))
            + motd_bytes
        )
        self.sock.sendto(response, addr)

    def _build_motd(self):
        return (
            f"MCPE;LiteServer;113;1.1.5;0;10;"
            f"{self.server_guid};world;Survival;1;19132;19133"
        )

    def _handle_open_connection_request_1(self, data, addr):
        if len(data) < 18:
            return
        protocol_version = data[17]
        self.logger.info(f"OpenConnReq1 protocol={protocol_version} len={len(data)} from {addr}")
        if protocol_version != 8:
            self.logger.warning(f"Unsupported RakNet protocol {protocol_version}, expected 8")
            return
        mtu = min(len(data) + 46, 1400)
        response = (
            b"\x06"
            + MAGIC
            + struct.pack(">Q", self.server_guid)
            + b"\x00"
            + struct.pack(">H", mtu)
        )
        self.sock.sendto(response, addr)
        self.logger.info(f"Sent Reply 1 to {addr} with mtu={mtu}")

    def _handle_open_connection_request_2(self, data, addr):
        if len(data) < 18:
            return
        offset = 17
        try:
            ip, port, offset = _read_address(data, offset)
        except ValueError:
            return
        mtu = struct.unpack(">H", data[offset:offset + 2])[0]
        offset += 2
        client_guid = struct.unpack(">Q", data[offset:offset + 8])[0]
        response = (
            b"\x08"
            + MAGIC
            + struct.pack(">Q", self.server_guid)
            + _write_address(addr[0], addr[1])
            + struct.pack(">H", mtu)
            + b"\x00"
        )
        self.logger.info(f"Sent Reply 2 to {addr} with mtu={mtu}, client_guid={client_guid}")
        self.sock.sendto(response, addr)
        self.sessions[addr] = {
            "client_guid": client_guid,
            "mtu": mtu,
            "state": "OPEN_CONNECTION_REQUEST_2",
            "seq": 0,
            "last_seen": time.time(),
        }

    def _handle_connection_request(self, data, addr):
        if len(data) < 18:
            return
        client_time = data[9:17]
        internal_addr = _write_address("127.0.0.1", 0)
        system_addresses = internal_addr * 10
        server_time = struct.pack(">Q", int(time.time() * 1000))
        response = (
            b"\x10"
            + _write_address(addr[0], addr[1])
            + struct.pack(">H", 0)
            + system_addresses
            + client_time
            + server_time
        )
        self._send_frame_set(addr, response)
        self.logger.info(f"Sent ConnectionRequestAccepted (0x10) to {addr}")
        if addr in self.sessions:
            self.sessions[addr]["state"] = "CONNECTED"

    def _handle_new_incoming_connection(self, data, addr):
        if addr in self.sessions:
            self.sessions[addr]["state"] = "HANDSHAKE_DONE"
            self.sessions[addr]["last_seen"] = time.time()
            self.logger.info(f"RakNet handshake done with {addr}")

    def preload_spawn_chunks(self, radius=4):
        import multiprocessing as mp
        coords = [(cx, cz) for cx in range(-radius, radius + 1) for cz in range(-radius, radius + 1)]
        total = len(coords)
        self.logger.info(f"Generating spawn chunks (radius {radius}, total {total})...")
        to_generate = []
        for cx, cz in coords:
            key = (cx, cz)
            extra = self.world_storage.load_chunk(0, cx, cz)
            if extra is not None:
                self.chunks[key] = extra
            else:
                to_generate.append((cx, cz))
        if not to_generate:
            self.logger.info("All spawn chunks loaded from disk.")
            return
        seed = self.generator.seed
        dimension = self.generator.dimension
        workers = min(mp.cpu_count(), len(to_generate))
        with mp.Pool(workers) as pool:
            results = pool.starmap(
                _generate_chunk_worker,
                [(seed, dimension, cx, cz) for cx, cz in to_generate],
            )
        done = 0
        for cx, cz, payload, comp in results:
            self.world_storage.save_chunk(0, cx, cz, payload)
            self.chunks[(cx, cz)] = payload
            self.compressed_chunks[(cx, cz)] = comp
            done += 1
            if done % max(1, total // 10) == 0 or done == total:
                self.logger.info(f"  Generating world... {done}/{total} ({done * 100 // total}%)")
        self.logger.info("World generated!")

    def _save_session_player(self, sess):
        username = sess.get("username")
        inv = sess.get("inventory")
        if not username or inv is None:
            return
        data = self.world_storage.load_player_data(username)
        data["inventory"] = inv.to_list()
        self.world_storage.save_player_data(username, data)

    def save_world(self):
        self.world_storage.save_all(0, self.chunks)
        for sess in self.sessions.values():
            self._save_session_player(sess)
        self.logger.info(f"Saved {len(self.chunks)} chunks and players to disk")
    
    def close(self):
        if hasattr(self, "gen_pool"):
            for p in getattr(self.gen_pool, "_processes", {}).values():
                try:
                    p.terminate()
                except Exception:
                    pass
            self.gen_pool.shutdown(wait=False, cancel_futures=True)
        try:
            self.sock.close()
        except Exception:
            pass

_WORKER_GEN = None

def _generate_chunk_worker(seed, dimension, chunk_x, chunk_z):
    global _WORKER_GEN
    import zlib
    from ...world.generator.SimpleGenerator import SimpleGenerator
    from ..mcpe.protocol.LevelChunkPacket import LevelChunkPacket, make_chunk_payload_from_generator

    if _WORKER_GEN is None or _WORKER_GEN.seed != seed or _WORKER_GEN.dimension != dimension:
        _WORKER_GEN = SimpleGenerator(seed=seed, dimension=dimension)

    extra = make_chunk_payload_from_generator(_WORKER_GEN, chunk_x, chunk_z, 6)

    # Сразу собираем и сжимаем готовый 0xfe батч в фоновом процессе, чтобы не грузить главный поток!
    pkt = LevelChunkPacket()
    pkt.chunk_x = chunk_x
    pkt.chunk_z = chunk_z
    pkt.extra_payload = extra
    pkt.encode()

    inner = bytes([pkt.pid()]) + pkt._raw
    batch = RakNetInterface._encode_varint(len(inner)) + inner
    compressed_batch = b"\xfe" + zlib.compress(batch, 1)
    return chunk_x, chunk_z, extra, compressed_batch

def _init_worker():
    import signal
    signal.signal(signal.SIGINT, signal.SIG_IGN)
