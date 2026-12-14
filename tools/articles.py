"""Proofreading-article pages (DATA.DPK S0639-S0671): export every picture to PNG and rebuild from edited PNGs.
  python3 articles.py export DATA_DIR OUT_DIR
  python3 articles.py rebuild DATA_DIR PNG_DIR OUT_DIR     (re-encodes any PNG whose name matches, writes new XDTs)
Pictures: <file>_main.png (288x144 paragraph) and <file>_p<id>.png (red-ink correction patch drawn at the
record's rect when that typo is found). Colours are 15-bit; blue's lowest bit is dropped by the format."""
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import xdtimg

FILES = ['S%04d.XDT' % n for n in range(636, 672)]

def records(x):
    """Header records with a picture rect: (record_offset, id, flag, x, y, w, h)."""
    out = []
    i = 0x18
    first = struct.unpack('>I', x[0x18:0x1c])[0]
    while i + 24 <= first:
        ptr, rid, flag, kind, rx, ry, rw, rh = struct.unpack('>IHHIHHHH', x[i:i + 20])
        if rid and rw and rh and rw <= 288 and rh <= 144: out.append((i, rid, flag, rx, ry, rw, rh))
        i += 24
    return out

def images(x):
    """[(chunk_offset, stream_start, w, h, label)] for every picture chunk."""
    t, ents = xdtimg.chunk_table(x)
    W, H = struct.unpack('>HH', x[16:20])
    recs = records(x)
    res, ri = [], 0
    for o, s, fl in ents:
        typ = x[o:o + 2]
        if typ not in (b'\x80\x31', b'\x80\x30'): continue
        st = o + (12 if typ == b'\x80\x31' else 8)
        if not res:
            res.append((o, st, W, H, 'main'))
        else:
            _, rid, flag, rx, ry, rw, rh = recs[ri]; ri += 1
            res.append((o, st, rw, rh, 'p%04x' % rid))
    return res

def to_png(pix, w, h, path):
    a = np.array(pix, dtype=np.uint16).reshape(h, w)
    rgb = np.dstack([(a & 31) << 3, ((a >> 5) & 31) << 3, ((a >> 10) & 31) << 3]).astype(np.uint8)
    alpha = np.where(a == 0, 0, 255).astype(np.uint8)
    Image.fromarray(np.dstack([rgb, alpha]), 'RGBA').save(path)

def from_png(path):
    im = np.array(Image.open(path).convert('RGBA')).astype(np.uint16)
    v = ((im[:, :, 2] >> 3) << 10) | ((im[:, :, 1] >> 3) << 5) | (im[:, :, 0] >> 3) | 0x8000
    v[im[:, :, 3] < 128] = 0
    return [int(p) for p in v.flatten()], im.shape[1], im.shape[0]

def export(data_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for f in FILES:
        x = open(os.path.join(data_dir, f), 'rb').read()
        for o, st, w, h, lab in images(x):
            pix, end = xdtimg.decode(x, w, h, st)
            to_png(pix, w, h, os.path.join(out_dir, '%s_%s.png' % (f[:-4], lab)))
        print(f, [(lab, w, h) for o, st, w, h, lab in images(x)])

def replace_chunk(x, chunk_off, stream):
    if x[chunk_off:chunk_off + 2] == b'\x80\x31':
        return xdtimg.replace_image(x, chunk_off, stream)
    t, ents = xdtimg.chunk_table(x)
    k = [e[0] for e in ents].index(chunk_off)
    o, s, fl = ents[k]
    st = bytes(stream) + b'\0' * (-len(stream) % 4)
    newch = x[o:o + 8] + st
    delta = len(newch) - s
    out = bytearray(x[:o] + newch + x[o + s:])
    for j, (oo, ss, ff) in enumerate(ents):
        out[t + 8 * j:t + 8 * j + 8] = struct.pack('>II', (oo + delta if oo > o else oo) | ff, len(newch) if j == k else ss)
    return bytes(out)

def rebuild(data_dir, png_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for f in FILES:
        x = open(os.path.join(data_dir, f), 'rb').read()
        changed = False
        for lab in [im[4] for im in images(x)]:
            p = os.path.join(png_dir, '%s_%s.png' % (f[:-4], lab))
            if not os.path.exists(p): continue
            o, st, w, h, _ = [im for im in images(x) if im[4] == lab][0]
            pix, pw, ph = from_png(p)
            assert (pw, ph) == (w, h), (p, pw, ph, w, h)
            old, _ = xdtimg.decode(x, w, h, st)
            if old == [(q & 0x7bff) | (0x8000 if q & 0x7bff else 0) for q in pix]: continue
            x = replace_chunk(x, o, xdtimg.encode(pix, w, h)); changed = True
        if changed:
            open(os.path.join(out_dir, f), 'wb').write(x); print('rebuilt', f, len(x))

if __name__ == '__main__':
    {'export': export, 'rebuild': rebuild}[sys.argv[1]](*sys.argv[2:])
