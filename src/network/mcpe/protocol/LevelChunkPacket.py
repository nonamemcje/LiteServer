import numpy as np
from .DataPacket import DataPacket
from .Packet import Packet
from . import ProtocolInfo
from ....world.generator.StructureGenerator import StructureGenerator

_STRUCT_GEN_CACHE = {}

def _get_struct_gen(seed):
    sg = _STRUCT_GEN_CACHE.get(seed)
    if sg is None:
        sg = StructureGenerator(seed)
        _STRUCT_GEN_CACHE[seed] = sg
    return sg

def _get_region_chunk(region_x, region_z, spacing, separation, seed, salt):
    # Детерминированный хэш региона, дающий ровно 1 чанк внутри региона [0 .. spacing - separation]
    h = ((region_x * 341873128712 + region_z * 132897987541 + seed + salt) ^ (region_x * 987654321)) & 0xFFFFFFFF
    span = max(1, spacing - separation)
    target_cx = region_x * spacing + (h % span)
    target_cz = region_z * spacing + ((h >> 16) % span)
    return target_cx, target_cz

def _place_fossil_fast(generator, sg, set_blk, chunk_x, chunk_z, max_y):
    spacing = 24
    separation = 8
    rx = chunk_x // spacing
    rz = chunk_z // spacing
    target_cx, target_cz = _get_region_chunk(rx, rz, spacing, separation, generator.seed, 0x1234)
    if chunk_x != target_cx or chunk_z != target_cz:
        return

    sx = chunk_x * 16 + 8
    sz = chunk_z * 16 + 8
    biome = generator.get_biome(sx, sz)
    if biome != generator.BIOME_DESERT:
        return
    base_y = generator.get_height(sx, sz) - 4
    if base_y < 4 or base_y >= max_y - 4:
        return
    for i in range(6):
        set_blk(5 + i, base_y, 8, 216)
        if i % 2 == 0:
            set_blk(5 + i, base_y + 1, 7, 216)
            set_blk(5 + i, base_y + 1, 9, 216)
    set_blk(6, base_y + 1, 8, 16)


def _place_outpost_fast(generator, sg, set_blk, chunk_x, chunk_z, max_y):
    spacing = 32
    separation = 10
    rx = chunk_x // spacing
    rz = chunk_z // spacing
    target_cx, target_cz = _get_region_chunk(rx, rz, spacing, separation, generator.seed, 0x5678)
    if chunk_x != target_cx or chunk_z != target_cz:
        return

    sx = chunk_x * 16 + 8
    sz = chunk_z * 16 + 8
    biome = generator.get_biome(sx, sz)
    if biome not in (generator.BIOME_PLAINS, generator.BIOME_FOREST):
        return
    base_y = generator.get_height(sx, sz) + 1
    # Не ставим аванпост в воде или слишком высоко
    if base_y <= 63 or base_y + 22 >= max_y:
        return

    lbx, lbz = 8, 8

    # 1. Каменный цоколь (высота 0..4, ширина 7x7)
    for dy in range(5):
        for dx in range(-3, 4):
            for dz in range(-3, 4):
                is_edge = abs(dx) == 3 or abs(dz) == 3
                is_corner = abs(dx) == 3 and abs(dz) == 3
                if dy == 0:
                    set_blk(lbx + dx, base_y + dy, lbz + dz, 4)
                elif is_corner:
                    set_blk(lbx + dx, base_y + dy, lbz + dz, 17)
                elif is_edge:
                    if dy == 4:
                        set_blk(lbx + dx, base_y + dy, lbz + dz, 98)
                    elif not (dz == 3 and abs(dx) <= 1 and dy <= 2):
                        set_blk(lbx + dx, base_y + dy, lbz + dz, 48 if (dx + dy) % 2 == 0 else 4)

    # 2. Средний ярус башни (высота 5..12, ширина 5x5)
    for dy in range(5, 13):
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                is_edge = abs(dx) == 2 or abs(dz) == 2
                is_corner = abs(dx) == 2 and abs(dz) == 2
                if dy in (5, 9):
                    set_blk(lbx + dx, base_y + dy, lbz + dz, 5)
                elif is_corner:
                    set_blk(lbx + dx, base_y + dy, lbz + dz, 17)
                elif is_edge:
                    if dy in (7, 11) and (dx == 0 or dz == 0):
                        set_blk(lbx + dx, base_y + dy, lbz + dz, 85)
                    else:
                        set_blk(lbx + dx, base_y + dy, lbz + dz, 5)

    # 3. Верхняя смотровая площадка (высота 13..17, выступ 9x9)
    for dx in range(-4, 5):
        for dz in range(-4, 5):
            if abs(dx) == 4 and abs(dz) == 4:
                continue
            set_blk(lbx + dx, base_y + 13, lbz + dz, 5)
            if abs(dx) == 4 or abs(dz) == 4:
                set_blk(lbx + dx, base_y + 14, lbz + dz, 85)
                if (abs(dx) == 4 and abs(dz) == 3) or (abs(dz) == 4 and abs(dx) == 3):
                    set_blk(lbx + dx, base_y + 15, lbz + dz, 85)
                    set_blk(lbx + dx, base_y + 16, lbz + dz, 50)

    # 4. Шатровая крыша (высота 17..20)
    for step, r in enumerate((3, 2, 1, 0)):
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if step < 3 and abs(dx) < r and abs(dz) < r:
                    continue
                set_blk(lbx + dx, base_y + 17 + step, lbz + dz, 5)

    # 5. Лестница и сундук наверху
    for dy in range(1, 14):
        set_blk(lbx, base_y + dy, lbz, 17)
        set_blk(lbx, base_y + dy, lbz - 1, 65)
    set_blk(lbx + 1, base_y + 14, lbz, 54)

def make_chunk_payload_from_generator(generator, chunk_x, chunk_z, sub_chunk_count=6):
    max_y = sub_chunk_count * 16
    blocks = np.zeros((16, 16, max_y), dtype=np.uint8)
    block_meta = np.zeros((16, 16, max_y), dtype=np.uint8)

    base_wx = chunk_x * 16
    base_wz = chunk_z * 16

    heights = np.empty((16, 16), dtype=np.int32)
    biomes = np.empty((16, 16), dtype=np.uint8)
    for bx in range(16):
        wx = base_wx + bx
        for bz in range(16):
            wz = base_wz + bz
            heights[bx, bz] = generator.get_height(wx, wz)
            biomes[bx, bz] = generator.get_biome(wx, wz)

    y_grid = np.arange(max_y, dtype=np.int32)[None, None, :]
    h_grid = heights[:, :, None]
    b_grid = biomes[:, :, None]

    gx = (base_wx + np.arange(16, dtype=np.float32))[:, None, None]
    gz = (base_wz + np.arange(16, dtype=np.float32))[None, :, None]
    gy = y_grid.astype(np.float32)

    SEA_LEVEL = 62

    if generator.dimension == generator.DIM_NETHER:
        blocks[y_grid <= h_grid] = 87
        blocks[:, :, 0] = 11
    elif generator.dimension == generator.DIM_END:
        blocks[y_grid <= h_grid] = 121
    else:
        blocks[y_grid <= h_grid] = 1

        dirt_mask = (y_grid > h_grid - 4) & (y_grid < h_grid)
        blocks[dirt_mask & (b_grid == generator.BIOME_DESERT)] = 12
        blocks[dirt_mask & (b_grid != generator.BIOME_DESERT)] = 3

        top_mask = (y_grid == h_grid)
        blocks[top_mask & (b_grid == generator.BIOME_DESERT)] = 12
        blocks[top_mask & (b_grid == generator.BIOME_SNOW)] = 80
        blocks[top_mask & (b_grid != generator.BIOME_DESERT) & (b_grid != generator.BIOME_SNOW)] = 2

        shore_noise = np.sin(gx * 0.12) * np.cos(gz * 0.12) + 0.5 * np.sin((gx - gz) * 0.07)

        underwater_top = (y_grid == h_grid) & (h_grid < SEA_LEVEL) & (b_grid != generator.BIOME_DESERT)
        blocks[underwater_top] = 3
        blocks[underwater_top & (shore_noise > 0.45)] = 13
        blocks[underwater_top & (shore_noise < -0.65)] = 82

        beach_mask = (
            (y_grid == h_grid)
            & (b_grid != generator.BIOME_SNOW)
            & (
                ((h_grid == SEA_LEVEL) & (shore_noise > 0.15))
                | ((h_grid >= SEA_LEVEL - 1) & (h_grid <= SEA_LEVEL + 2) & (shore_noise > 0.55))
            )
        )
        blocks[beach_mask] = 12

        water_mask = (y_grid > h_grid) & (y_grid <= SEA_LEVEL)
        blocks[water_mask] = 9

        ice_mask = (y_grid == SEA_LEVEL) & (h_grid < SEA_LEVEL) & (b_grid == generator.BIOME_SNOW)
        blocks[ice_mask] = 79

        cave_val = np.sin(gx / 12.0 + gy / 8.0) * np.cos(gz / 12.0 - gy / 8.0) + 0.5 * np.sin((gx + gz + gy) / 18.0)
        cave_mask = (np.abs(cave_val) < 0.07) & (y_grid >= 8) & (y_grid < h_grid - 4) & (h_grid > SEA_LEVEL + 2)
        blocks[cave_mask] = 0

        ore_val = np.sin(gx * 0.4 + gy * 0.7) * np.cos(gz * 0.4 - gy * 0.5)
        stone_low = (blocks == 1) & (y_grid < 40)
        blocks[stone_low & (ore_val > 0.88)] = 16
        blocks[stone_low & (ore_val < -0.90)] = 15
        blocks[(blocks == 1) & (y_grid < 18) & (ore_val > 0.94)] = 56

        blocks[:, :, 0] = 7

    def set_blk(lx, ly, lz, bid):
        if 0 <= lx < 16 and 0 <= lz < 16 and 0 <= ly < max_y:
            blocks[lx, lz, ly] = bid

    sg = _get_struct_gen(generator.seed)
    _place_fossil_fast(generator, sg, set_blk, chunk_x, chunk_z, max_y)
    _place_outpost_fast(generator, sg, set_blk, chunk_x, chunk_z, max_y)

    if generator.dimension == generator.DIM_OVERWORLD:
        for bx in range(16):
            wx = base_wx + bx
            for bz in range(16):
                wz = base_wz + bz
                biome = int(biomes[bx, bz])
                base_y = int(heights[bx, bz]) + 1
                if base_y <= 1 or base_y >= max_y - 8:
                    continue

                ground_id = blocks[bx, bz, base_y - 1]
                h_val = ((wx * 374761393 + wz * 668265263 + generator.seed * 1442695041) ^ (wx * 1274126177)) & 0xFFFF

                if ground_id in (2, 12) and base_y == SEA_LEVEL + 1 and (h_val % 9) == 0:
                    for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nx, nz = bx + dx, bz + dz
                        if 0 <= nx < 16 and 0 <= nz < 16 and blocks[nx, nz, SEA_LEVEL] == 9:
                            cane_h = 2 + (h_val % 3)
                            blocks[bx, bz, base_y:base_y + cane_h] = 83
                            break
                    if blocks[bx, bz, base_y] == 83:
                        continue

                if ground_id == 2:
                    if 2 <= bx <= 13 and 2 <= bz <= 13:
                        density = 1900 if biome == generator.BIOME_FOREST else (500 if biome == generator.BIOME_SNOW else 350)
                        if h_val < density:
                            if biome == generator.BIOME_SNOW:
                                trunk_h = 6 + (h_val % 3)
                                for dy in range(2, trunk_h + 2):
                                    r = 2 if dy in (2, 4) else (1 if dy < trunk_h + 1 else 0)
                                    for dx in range(-r, r + 1):
                                        for dz in range(-r, r + 1):
                                            if abs(dx) == r and abs(dz) == r and r > 0:
                                                continue
                                            blocks[bx + dx, bz + dz, base_y + dy] = 18
                                            block_meta[bx + dx, bz + dz, base_y + dy] = 1
                                blocks[bx, bz, base_y:base_y + trunk_h] = 17
                                block_meta[bx, bz, base_y:base_y + trunk_h] = 1
                            else:
                                tree_meta = 2 if (h_val % 3) == 0 else 0
                                trunk_h = 4 + (h_val % 2)
                                for dy in range(trunk_h - 2, trunk_h + 2):
                                    r = 2 if dy < trunk_h else 1
                                    for dx in range(-r, r + 1):
                                        for dz in range(-r, r + 1):
                                            if abs(dx) == r and abs(dz) == r:
                                                if dy == trunk_h + 1 or ((dx + dz + dy + h_val) & 1) == 0:
                                                    continue
                                            blocks[bx + dx, bz + dz, base_y + dy] = 18
                                            block_meta[bx + dx, bz + dz, base_y + dy] = tree_meta
                                blocks[bx, bz, base_y:base_y + trunk_h] = 17
                                block_meta[bx, bz, base_y:base_y + trunk_h] = tree_meta
                            continue

                    veg = h_val & 0xFF
                    if veg < 90:
                        blocks[bx, bz, base_y] = 31
                        block_meta[bx, bz, base_y] = 1
                    elif veg < 98:
                        blocks[bx, bz, base_y] = 37
                    elif veg < 105:
                        blocks[bx, bz, base_y] = 38
                    elif veg == 106 and (h_val >> 8) < 15:
                        blocks[bx, bz, base_y] = 86
                        block_meta[bx, bz, base_y] = h_val & 3

    sky_full = b"\xff" * 2048
    block_zero = b"\x00" * 2048
    parts = [bytes([sub_chunk_count])]
    for sy in range(sub_chunk_count):
        sub_bytes = blocks[:, :, sy * 16:(sy + 1) * 16].tobytes()
        m_slice = block_meta[:, :, sy * 16:(sy + 1) * 16].ravel()
        packed_meta = (m_slice[0::2] | (m_slice[1::2] << 4)).astype(np.uint8).tobytes()
        parts.append(b"\x00")
        parts.append(sub_bytes)
        parts.append(packed_meta)
        parts.append(sky_full)
        parts.append(block_zero)

    parts.append(b"\xff" * 256)
    parts.append(biomes.tobytes())
    parts.append(b"\x00\x00")
    return b"".join(parts)


class LevelChunkPacket(DataPacket):
    NETWORK_ID = ProtocolInfo.LEVEL_CHUNK_PACKET

    def __init__(self, chunk_x=0, chunk_z=0, extra_payload=b""):
        super().__init__()
        self.chunk_x = chunk_x
        self.chunk_z = chunk_z
        self.extra_payload = extra_payload

    def encode(self):
        p = Packet()
        p.put_varint(self.chunk_x)
        p.put_varint(self.chunk_z)
        p.put_byte_array(self.extra_payload)
        self._raw = p.get_buffer()

    def decode(self):
        p = Packet(self._raw)
        self.chunk_x = p.get_varint()
        self.chunk_z = p.get_varint()
        self.extra_payload = p.get_byte_array()

def set_block_in_payload(payload, lx, ly, lz, block_id, block_data=0):
    if not payload or not (0 <= lx < 16 and 0 <= lz < 16 and 0 <= ly < 256):
        return payload
    buf = bytearray(payload)
    sub_count = buf[0]
    sy = ly >> 4
    if sy >= sub_count:
        return payload

    # Каждый субчанк в MCPE 1.1.5 весит 10241 байт:
    # 1 байт версия + 4096 block_ids + 2048 block_data + 2048 sky_light + 2048 block_light
    sub_offset = 1 + sy * 10241
    idx = (lx << 8) | (lz << 4) | (ly & 15)

    # Записываем ID блока
    buf[sub_offset + 1 + idx] = block_id & 0xFF

    # Записываем метаданные (4 бита на блок)
    meta_offset = sub_offset + 1 + 4096 + (idx >> 1)
    old_byte = buf[meta_offset]
    if (idx & 1) == 0:
        buf[meta_offset] = (old_byte & 0xF0) | (block_data & 0x0F)
    else:
        buf[meta_offset] = (old_byte & 0x0F) | ((block_data & 0x0F) << 4)

    return bytes(buf)
    
def get_block_from_payload(payload, lx, ly, lz):
    if not payload or not (0 <= lx < 16 and 0 <= lz < 16 and 0 <= ly < 256):
        return (1, 0)
    sub_count = payload[0]
    sy = ly >> 4
    if sy >= sub_count:
        return (0, 0)

    sub_offset = 1 + sy * 10241
    idx = (lx << 8) | (lz << 4) | (ly & 15)
    block_id = payload[sub_offset + 1 + idx]

    meta_byte = payload[sub_offset + 1 + 4096 + (idx >> 1)]
    block_data = (meta_byte & 0x0F) if (idx & 1) == 0 else (meta_byte >> 4)
    return (block_id, block_data)
