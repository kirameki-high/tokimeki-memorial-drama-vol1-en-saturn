"""Write a file back into a DIRF .DPK stored on a MODE1/2352 image copy, updating size and CRC-32/BZIP2."""
import os
import struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sz, cdsector

def read_iso(img, off, n):
    out = b''
    with open(img, 'rb') as f:
        lba, o = divmod(off, 2048)
        while len(out) < o + n:
            f.seek(lba * 2352 + 16); out += f.read(2048); lba += 1
    return out[o:o + n]

def replace(img, dpk_lba, name, data):
    base = dpk_lba * 2048
    hdr = read_iso(img, base, 0x20)
    n = struct.unpack('>I', hdr[12:16])[0]
    ents = read_iso(img, base + 0x20, 24 * n)
    rows = [(ents[24*i:24*i+12].rstrip(b'\0').decode(), *struct.unpack('>III', ents[24*i+12:24*i+24])) for i in range(n)]
    idx = [r[0] for r in rows].index(name)
    off = rows[idx][1]
    nxt = min([r[1] for r in rows if r[1] > off] or [off + ((rows[idx][2] + 2047) & ~2047)])
    if len(data) > nxt - off:
        raise ValueError('%s: %d bytes > slot %d' % (name, len(data), nxt - off))
    pad = b'\0' * (((len(data) + 2047) & ~2047) - len(data))
    cdsector.patch(img, base + off, data + pad if off + len(data + pad) <= nxt else data)
    cdsector.patch(img, base + 0x20 + 24 * idx + 16, struct.pack('>II', len(data), sz.crc32_bzip2(data)))
    return nxt - off - len(data)
