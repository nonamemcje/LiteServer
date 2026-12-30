import struct


class Packet:
    def __init__(self, buffer=b""):
        self._buffer = bytearray(buffer)
        self._offset = 0

    # --- чтение ---
    def get(self, length):
        if self._offset + length > len(self._buffer):
            raise ValueError("Not enough bytes")
        out = self._buffer[self._offset:self._offset + length]
        self._offset += length
        return bytes(out)

    def get_byte(self):
        return struct.unpack(">b", self.get(1))[0]

    def get_ubyte(self):
        return struct.unpack(">B", self.get(1))[0]

    def get_short(self):
        return struct.unpack(">h", self.get(2))[0]

    def get_ushort(self):
        return struct.unpack(">H", self.get(2))[0]

    def get_int(self):
        return struct.unpack(">i", self.get(4))[0]

    def get_uint(self):
        return struct.unpack(">I", self.get(4))[0]

    def get_long(self):
        return struct.unpack(">q", self.get(8))[0]

    def get_ulong(self):
        return struct.unpack(">Q", self.get(8))[0]

    def get_float(self):
        return struct.unpack("<f", self.get(4))[0]

    def get_double(self):
        return struct.unpack("<d", self.get(8))[0]

    def get_string(self):
        length = self.get_unsigned_varint()
        return self.get(length).decode("utf-8")

    def get_unsigned_varint(self):
        result = 0
        shift = 0
        while True:
            b = self.get_ubyte()
            result |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
        return result

    def get_varint(self):
        result = self.get_unsigned_varint()
        return (result >> 1) ^ -(result & 1)
    
    def get_slot(self):
        item_id = self.get_varint()
        if item_id <= 0:
            return (0, 0, 0, b"")
        aux = self.get_varint()
        damage = aux >> 8
        count = aux & 0xFF
        nbt_len = struct.unpack("<h", self.get(2))[0]
        nbt = self.get(nbt_len) if nbt_len > 0 else b""
        return (item_id, damage, count, nbt)

    # --- запись ---
    def put(self, data):
        self._buffer.extend(data)

    def put_byte(self, value):
        self._buffer.extend(struct.pack(">b", value))

    def put_ubyte(self, value):
        self._buffer.extend(struct.pack(">B", value))

    def put_short(self, value):
        self._buffer.extend(struct.pack(">h", value))

    def put_ushort(self, value):
        self._buffer.extend(struct.pack(">H", value))

    def put_int(self, value):
        self._buffer.extend(struct.pack(">i", value))

    def put_uint(self, value):
        self._buffer.extend(struct.pack(">I", value))

    def put_long(self, value):
        self._buffer.extend(struct.pack(">q", value))

    def put_ulong(self, value):
        self._buffer.extend(struct.pack(">Q", value))

    def put_float(self, value):
        self._buffer.extend(struct.pack("<f", value))

    def put_double(self, value):
        self._buffer.extend(struct.pack("<d", value))

    def put_string(self, value):
        encoded = value.encode("utf-8")
        self.put_unsigned_varint(len(encoded))
        self.put(encoded)

    def put_unsigned_varint(self, value):
        while True:
            b = value & 0x7F
            value >>= 7
            if value:
                self._buffer.append(b | 0x80)
            else:
                self._buffer.append(b)
                break

    def put_slot(self, item_id, damage=0, count=1, nbt=b""):
        if item_id <= 0 or count <= 0:
            self.put_varint(0)
            return
        self.put_varint(item_id)
        aux = ((damage & 0x7FFF) << 8) | (count & 0xFF)
        self.put_varint(aux)
        self.put(struct.pack("<h", len(nbt)))
        if nbt:
            self.put(nbt)
        self.put_unsigned_varint(0)
        self.put_unsigned_varint(0)

    def get_varint(self):
        result = self.get_unsigned_varint()
        return (result >> 1) ^ -(result & 1)

    def put_varint(self, value):
        value = int(value) & 0xFFFFFFFF
        if value & 0x80000000:
            zigzag = ((~value & 0xFFFFFFFF) << 1) | 1
        else:
            zigzag = value << 1
        self.put_unsigned_varint(zigzag)

    def get_buffer(self):
        return bytes(self._buffer)
    
    def get_byte_array(self):
        return self.get(self.get_unsigned_varint())

    def put_byte_array(self, data):
        self.put_unsigned_varint(len(data))
        self.put(data)

    def reset(self):
        self._buffer = bytearray()
        self._offset = 0