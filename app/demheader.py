"""Чтение заголовка Deadlock-реплея (.dem, формат PBDEMS2) без сторонних библиотек.

Формат: 8 байт magic "PBDEMS2\\0", 4 байта смещение FileInfo, 4 байта смещение spawn groups,
далее поток команд: varint(cmd) varint(tick) varint(size) body.
Флаг сжатия DEM_IsCompressed = 0x40 (тело сжато raw-snappy).
Первая команда — DEM_FileHeader (1) с protobuf CDemoFileHeader.
"""

import struct

MAGIC = b"PBDEMS2\x00"
DEM_FILE_HEADER = 1
DEM_IS_COMPRESSED = 0x40

# Поля CDemoFileHeader (demo.proto Source 2)
HEADER_FIELDS = {
    1: "demo_file_stamp",
    2: "network_protocol",
    3: "server_name",
    4: "client_name",
    5: "map_name",
    6: "game_directory",
    7: "fullpackets_version",
    8: "allow_clientside_entities",
    9: "allow_clientside_particles",
    10: "addons",
    11: "demo_version_name",
    12: "demo_version_guid",
    13: "build_num",
    14: "game",
    15: "server_start_tick",
}
STRING_FIELDS = {1, 3, 4, 5, 6, 10, 11, 12, 14}


class DemError(Exception):
    pass


def read_varint(buf, pos):
    result = 0
    shift = 0
    while True:
        if pos >= len(buf):
            raise DemError("обрыв varint")
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, pos
        shift += 7
        if shift > 63:
            raise DemError("слишком длинный varint")


def snappy_decompress(data):
    """Raw snappy (без framing), как в Source 2 демках."""
    out_len, pos = read_varint(data, 0)
    out = bytearray()
    n = len(data)
    while pos < n:
        tag = data[pos]
        pos += 1
        kind = tag & 3
        if kind == 0:  # literal
            length = tag >> 2
            if length >= 60:
                nb = length - 59
                length = int.from_bytes(data[pos:pos + nb], "little")
                pos += nb
            length += 1
            out += data[pos:pos + length]
            pos += length
            continue
        if kind == 1:
            length = ((tag >> 2) & 7) + 4
            offset = ((tag >> 5) << 8) | data[pos]
            pos += 1
        elif kind == 2:
            length = (tag >> 2) + 1
            offset = int.from_bytes(data[pos:pos + 2], "little")
            pos += 2
        else:
            length = (tag >> 2) + 1
            offset = int.from_bytes(data[pos:pos + 4], "little")
            pos += 4
        if offset == 0 or offset > len(out):
            raise DemError("битый snappy-блок")
        start = len(out) - offset
        for i in range(length):  # побайтно: копии могут перекрываться
            out.append(out[start + i])
    if len(out) != out_len:
        raise DemError("snappy: длина не сошлась")
    return bytes(out)


def parse_protobuf(buf):
    """Плоский разбор protobuf: {номер_поля: значение} (последнее значение побеждает)."""
    fields = {}
    pos = 0
    while pos < len(buf):
        key, pos = read_varint(buf, pos)
        num, wire = key >> 3, key & 7
        if wire == 0:
            val, pos = read_varint(buf, pos)
        elif wire == 1:
            val = buf[pos:pos + 8]
            pos += 8
        elif wire == 2:
            ln, pos = read_varint(buf, pos)
            val = buf[pos:pos + ln]
            pos += ln
        elif wire == 5:
            val = buf[pos:pos + 4]
            pos += 4
        else:
            raise DemError(f"неизвестный wire type {wire}")
        fields[num] = val
    return fields


def read_header(path):
    """Возвращает dict с полями заголовка реплея."""
    with open(path, "rb") as f:
        head = f.read(16)
        if len(head) < 16:
            raise DemError("файл слишком короткий")
        if head[:8] != MAGIC:
            if head[:8] == b"HL2DEMO\x00":
                raise DemError("это демка Source 1, а не Deadlock")
            raise DemError("не похоже на реплей Deadlock (нет PBDEMS2)")
        chunk = f.read(1 << 18)  # заголовок всегда в начале, 256 КБ с запасом

    pos = 0
    cmd, pos = read_varint(chunk, pos)
    _tick, pos = read_varint(chunk, pos)
    size, pos = read_varint(chunk, pos)
    body = chunk[pos:pos + size]
    if len(body) < size:
        raise DemError("заголовок обрезан")
    compressed = bool(cmd & DEM_IS_COMPRESSED)
    cmd &= ~DEM_IS_COMPRESSED
    if cmd != DEM_FILE_HEADER:
        raise DemError(f"первая команда {cmd}, а не DEM_FileHeader")
    if compressed:
        body = snappy_decompress(body)

    raw = parse_protobuf(body)
    info = {}
    for num, val in raw.items():
        name = HEADER_FIELDS.get(num, f"field_{num}")
        if num in STRING_FIELDS and isinstance(val, (bytes, bytearray)):
            info[name] = val.decode("utf-8", "replace")
        elif isinstance(val, int):
            # int32 со знаком в protobuf кодируется как 64-битный varint
            info[name] = val - (1 << 64) if val >= 1 << 63 else val
        else:
            info[name] = val.hex()
    return info


DEM_FILE_INFO = 2


def read_fileinfo(path):
    """CDemoFileInfo из конца файла: длительность реплея. {} если не удалось."""
    try:
        with open(path, "rb") as f:
            head = f.read(16)
            off = int.from_bytes(head[8:12], "little")
            if head[:8] != MAGIC or off <= 16:
                return {}
            f.seek(off)
            chunk = f.read(1 << 16)
        pos = 0
        cmd, pos = read_varint(chunk, pos)
        _tick, pos = read_varint(chunk, pos)
        size, pos = read_varint(chunk, pos)
        body = chunk[pos:pos + size]
        compressed = bool(cmd & DEM_IS_COMPRESSED)
        if cmd & ~DEM_IS_COMPRESSED != DEM_FILE_INFO:
            return {}
        if compressed:
            body = snappy_decompress(body)
        raw = parse_protobuf(body)
        out = {}
        if isinstance(raw.get(1), (bytes, bytearray)) and len(raw[1]) == 4:
            out["playback_time"] = struct.unpack("<f", raw[1])[0]
        if isinstance(raw.get(2), int):
            out["playback_ticks"] = raw[2]
        return out
    except (OSError, DemError, IndexError, struct.error):
        return {}


def read_steam_inf(path):
    """steam.inf → dict (ClientVersion, PatchVersion, ...)."""
    data = {}
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if "=" in line:
                k, v = line.split("=", 1)
                data[k.strip()] = v.strip()
    return data


if __name__ == "__main__":
    import sys, json
    for p in sys.argv[1:]:
        try:
            print(p, json.dumps(read_header(p), ensure_ascii=False, indent=2))
        except (OSError, DemError) as e:
            print(p, "ОШИБКА:", e)
