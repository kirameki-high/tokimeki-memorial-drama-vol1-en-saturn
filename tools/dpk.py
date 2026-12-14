"""Read and write DIRF .DPK archives (big-endian). Entries: name[12], offset, size, CRC-32/BZIP2; data 2 KB aligned."""
import os
import struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sz import crc32_bzip2

def read(d):
    n = struct.unpack('>I', d[12:16])[0]
    out = []
    for i in range(n):
        e = d[0x20 + 24 * i:0x38 + 24 * i]
        name = e[:12].rstrip(b'\0').decode()
        off, size, crc = struct.unpack('>III', e[12:])
        out.append((name, d[off:off + size]))
    return d[:0x20], out

def write(header, files):
    n = len(files)
    table_end = 0x20 + 24 * n
    first = (table_end + 2047) & ~2047
    body, ents, pos = bytearray(), bytearray(), first
    for name, data in files:
        ents += name.encode().ljust(12, b'\0') + struct.pack('>III', pos, len(data), crc32_bzip2(data))
        pad = ((len(data) + 2047) & ~2047) - len(data)
        body += data + b'\0' * pad; pos += len(data) + pad
    hdr = bytearray(header)
    hdr[12:16] = struct.pack('>I', n)
    out = bytes(hdr) + bytes(ents)
    return out + b'\0' * (first - len(out)) + bytes(body)
