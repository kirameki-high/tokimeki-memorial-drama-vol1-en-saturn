"""Put the English proofreading-article XDTs into DATA.DPK and fix DATATBL sizes.
  python3 articles_dpk.py ORIG_DATA.DPK XDT_DIR OUT_DATA.DPK
Library: build(orig_bytes, xdt_dir) -> new DATA.DPK bytes."""
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dpk

def build(orig, xdt_dir):
    hdr, files = dpk.read(orig)
    files = [list(f) for f in files]
    tbl = bytearray(files[0][1])
    assert files[0][0] == 'DATATBL'
    count = struct.unpack('>I', tbl[:4])[0]
    pos = {struct.unpack('>I', tbl[4 + 12 * i:8 + 12 * i])[0]: i for i in range(count)}
    changed = 0
    for f in files[1:]:
        p = os.path.join(xdt_dir, f[0])
        if not os.path.exists(p): continue
        f[1] = open(p, 'rb').read(); changed += 1
        i = pos[int(f[0][1:5], 16)]
        tbl[8 + 12 * i:16 + 12 * i] = struct.pack('>II', len(f[1]), len(f[1]))
    files[0][1] = bytes(tbl)
    return dpk.write(hdr, [tuple(f) for f in files]), changed

def apply_to_image(img, xdt_dir):
    """Rebuild NAUTS/DATA.DPK of a built MODE1/2352 image with the article XDTs and relocate it there."""
    import iso, relocate
    l, s = {p: (l, s) for p, l, s in iso.files(img)}['NAUTS/DATA.DPK']
    with open(img, 'rb') as fh:
        fh.seek(l * 2352); raw = fh.read(((s + 2047) // 2048) * 2352)
    data = b''.join(raw[i + 16:i + 2064] for i in range(0, len(raw), 2352))[:s]
    new, n = build(data, xdt_dir)
    return n, relocate.relocate(img, 'NAUTS/DATA.DPK', new)

if __name__ == '__main__':
    out, n = build(open(sys.argv[1], 'rb').read(), sys.argv[2])
    open(sys.argv[3], 'wb').write(out)
    print('replaced', n, 'files;', len(out), 'bytes')
