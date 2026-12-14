"""Move a file to the end of the data track of a MODE1/2352 image and point the ISO9660 directory at it.
relocate(img, path_in_iso, data, blank_old=True): appends sectors, updates the directory record (LBA, size)
and the PVD volume space size. Works on a copy; never on the original."""
import struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdsector, iso

def bcd(n): return ((n // 10) << 4) | (n % 10)

def make_sector(lba, user):
    sec = bytearray(2352)
    sec[0:12] = b'\x00' + b'\xff' * 10 + b'\x00'
    a = lba + 150
    sec[12:15] = bytes([bcd(a // 4500), bcd(a // 75 % 60), bcd(a % 75)]); sec[15] = 1
    sec[16:16 + len(user)] = user
    cdsector.fix_sector(sec)
    return sec

def find_record(f, path):
    """Return (byte offset in image of the directory record, lba, size) for path like 'NAUTS/GAME1.DPK'."""
    pvd = iso.sector(f, 16); r = pvd[156:190]
    lba, size = struct.unpack('<I', r[2:6])[0], struct.unpack('<I', r[10:14])[0]
    parts = path.split('/')
    for k, part in enumerate(parts):
        for s in range((size + 2047) // 2048):
            d = iso.sector(f, lba + s); i = 0
            while i < 2048 and d[i]:
                ln = d[i]; nl = d[i + 32]
                nm = d[i + 33:i + 33 + nl].decode('latin1').split(';')[0]
                if nm == part:
                    elba, esz = struct.unpack('<I', d[i + 2:i + 6])[0], struct.unpack('<I', d[i + 10:i + 14])[0]
                    if k == len(parts) - 1:
                        return (lba + s) * 2048 + i, elba, esz
                    lba, size = elba, esz; break
                i += ln
            else:
                continue
            break
    raise KeyError(path)

def relocate(img, path, data, blank_old=True):
    with open(img, 'rb') as f:
        rec_off, old_lba, old_size = find_record(f, path)
    n_old = os.path.getsize(img) // 2352
    new_lba = n_old
    n = (len(data) + 2047) // 2048
    with open(img, 'ab') as f:
        for k in range(n):
            f.write(make_sector(new_lba + k, data[k * 2048:(k + 1) * 2048]))
    rec = struct.pack('<I', new_lba) + struct.pack('>I', new_lba) + struct.pack('<I', len(data)) + struct.pack('>I', len(data))
    cdsector.patch(img, rec_off + 2, rec)
    with open(img, 'rb') as f:
        pvd = iso.sector(f, 16)
    vs = struct.unpack('<I', pvd[80:84])[0] + n
    cdsector.patch(img, 16 * 2048 + 80, struct.pack('<I', vs) + struct.pack('>I', vs))
    if blank_old:
        cdsector.patch(img, old_lba * 2048, b'\0' * (((old_size + 2047) // 2048) * 2048))
    return old_lba, new_lba
