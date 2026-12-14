"""Minimal ISO9660 reader for MODE1/2352 images (user data at +16)."""
import struct, sys
def sector(f, lba, n=1):
    out = b''
    for i in range(n):
        f.seek((lba + i) * 2352 + 16); out += f.read(2048)
    return out
def walk(f, lba, size, path=''):
    d = sector(f, lba, (size + 2047) // 2048); i = 0
    while i < size:
        ln = d[i]
        if ln == 0: i = (i // 2048 + 1) * 2048; continue
        elba, esz = struct.unpack('<I', d[i+2:i+6])[0], struct.unpack('<I', d[i+10:i+14])[0]
        flags, nl = d[i+25], d[i+32]; name = d[i+33:i+33+nl]
        if name not in (b'\0', b'\1'):
            nm = name.decode().split(';')[0]
            if flags & 2: yield from walk(f, elba, esz, path + nm + '/')
            else: yield path + nm, elba, esz
        i += ln
def files(img):
    f = open(img, 'rb'); pvd = sector(f, 16); r = pvd[156:190]
    return list(walk(f, struct.unpack('<I', r[2:6])[0], struct.unpack('<I', r[10:14])[0]))
if __name__ == '__main__':
    for p, l, s in files(sys.argv[1]): print(p, l, s)
