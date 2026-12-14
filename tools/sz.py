"""GAMExx.SZ container: [u16 H code length][u16 S string-table length][H bytes code][S bytes strings, NUL-terminated][u32 trailer]."""
import struct, zlib

def parse(d):
    H, S = struct.unpack('>HH', d[:4])
    code = d[4:4 + H]
    table = d[4 + H:4 + H + S]
    trailer = d[4 + H + S:]
    assert len(trailer) == 4, len(trailer)
    assert table.endswith(b'\0')
    strings = table[:-1].split(b'\0')
    return code, strings, trailer

def build(code, strings, trailer):
    table = b'\0'.join(strings) + b'\0'
    if len(table) > 0xFFFF:
        raise ValueError('string table %d bytes > 65535' % len(table))
    return struct.pack('>HH', len(code), len(table)) + code + table + trailer

def crc32_bzip2(data):
    crc = 0xFFFFFFFF
    for b in data:
        crc ^= b << 24
        for _ in range(8):
            crc = ((crc << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if crc & 0x80000000 else (crc << 1) & 0xFFFFFFFF
    return crc ^ 0xFFFFFFFF

def enc_ascii(t):
    """Single-byte half-width ASCII: byte = 0x100 - ord(c), valid for 0x20..0x7E."""
    for c in t:
        if not 0x20 <= ord(c) <= 0x7e:
            raise ValueError('not encodable: %r' % c)
    return bytes(0x100 - ord(c) for c in t)
