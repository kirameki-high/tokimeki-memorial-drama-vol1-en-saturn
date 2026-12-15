"""Date cards in English. The card shown at the start of a scene ("4月18日（金） / 放課後") is a small picture
(about 86x29) baked into the scene's XDT in DATA.DPK, drawn over its own copy of the backdrop. The Japanese is
painted out (neighbour fill over the soft backdrop) and English drawn in its place.
usage: datecards.py --preview DATA_DIR OUT_PNG     contact sheet of every card, Japanese above English"""
import os, sys, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import xdtimg
from gfx_en import to555, from555, inpaint, dilate

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'NimbusSansNarrow-Bold.otf')

PLACE = {'ah': 'After School', 'lu': 'Lunch Break', 'ho': 'Home', 'st': 'Station', 'pk': 'Amusement Park',
         'sp': 'Sports Center', 'mt': 'School Match'}
WD = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

def day(m, d):                      # the game is set in spring 1997
    import datetime
    dt = datetime.date(1997, m, d)
    return '%s, %s %d' % (WD[dt.weekday()], ['Apr', 'May'][m - 4], d)

# (file, picture-chunk index) -> (month, day, place); month 0 = "Same day"
_lunch = [(4, 18), (4, 19), (4, 21), (4, 22), (4, 23), (4, 24), (4, 25), (4, 26), (4, 28), (4, 30), (5, 1), (5, 2)]
CARDS = {('S0103', 17): (4, 18, 'ah'),
         ('S010E', 31): (4, 27, 'ho'), ('S010E', 32): (4, 29, 'ho'), ('S010E', 33): (5, 3, 'ho'),
         ('S0129', 17): (4, 27, 'st'), ('S0129', 18): (4, 29, 'st'),
         ('S012A', 25): (0, 0, 'ah'),
         ('S0132', 1): (5, 4, 'mt'), ('S0140', 21): (4, 20, 'pk'), ('S0162', 6): (4, 29, 'sp'),
         ('S0181', 0): (4, 27, 'ho'), ('S0181', 1): (4, 29, 'ho'), ('S0181', 2): (5, 3, 'ho'),
         ('S0193', 1): (4, 18, 'ah'), ('S0213', 0): (4, 20, 'pk'), ('S0213', 1): (0, 0, 'pk')}
for i, (m, d) in enumerate(_lunch):
    CARDS[('S012A', 1 + i)] = (m, d, 'lu')
    CARDS[('S012A', 13 + i)] = (m, d, 'ah')

def lines(key):
    m, d, p = CARDS[key]
    return ('Same Day' if m == 0 else day(m, d)), PLACE[p]

def pictures(x):
    """[(k, chunk_offset, stream_start, w, h)] for the picture chunks whose size a header rect gives exactly."""
    t, ents = xdtimg.chunk_table(x)
    dims = set()
    for i in range(0, t - 8, 2):
        rx, ry, w, h = struct.unpack('>4H', x[i:i + 8])
        if 40 <= w <= 120 and 20 <= h <= 40 and rx <= 8 and ry <= 8: dims.add((w, h))
    out = []
    for k, (o, s, fl) in enumerate(ents):
        typ = x[o:o + 2]
        if typ not in (b'\x80\x30', b'\x80\x31'): continue
        st = o + (12 if typ == b'\x80\x31' else 8)
        for w, h in sorted(dims):
            try: _, end = xdtimg.decode(x[:o + s], w, h, st)
            except Exception: continue
            if o + s - 4 <= end <= o + s: out.append((k, o, st, w, h)); break
    return out

def read_card(x, st, w, h):
    pix, _ = xdtimg.decode(x, w, h, st)
    a = np.array(pix, dtype=np.uint16).reshape(h, w)
    return from555(a & 0x7fff), a == 0

def redraw(rgb, transparent, l1, l2, q=0):
    h, w, _ = rgb.shape
    f = rgb.astype(np.int16)
    mn = f.min(2); mx = f.max(2)
    inner = np.zeros((h, w), bool); inner[2:h - 2, 2:w - 2] = True
    text = inner & (mn >= 135) & (mx - mn <= 80)
    clean = inpaint(rgb, dilate(text, 1) & inner, 300)
    # English: white, with a soft dark edge so it reads over the light parts of the backdrop
    S = 4
    lay = Image.new('L', (w * S, h * S), 0); d = ImageDraw.Draw(lay)
    for t, cy in ((l1, 0.30), (l2, 0.72)):
        size = 11 * S
        while ImageFont.truetype(FONT, size).getlength(t) > (w - 8) * S: size -= 1
        d.text((w * S / 2, h * S * cy), t, font=ImageFont.truetype(FONT, size), fill=255, anchor='mm')
    a = np.array(lay.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255
    sh = np.zeros_like(a)
    for dy, dx in ((1, 0), (0, 1), (1, 1)):
        sh = np.maximum(sh, np.roll(np.roll(a, dy, 0), dx, 1))
    out = clean.astype(np.float32)
    out = out * (1 - 0.45 * sh[..., None])
    out = out * (1 - a[..., None]) + 255 * a[..., None]
    out = np.clip(out, 0, 255).astype(np.uint8)
    if q:                           # coarser colours inside the card, when the file must shrink to fit
        out[inner] = (out[inner] >> (3 + q)) << (3 + q) | (1 << (2 + q))
    out[~inner] = rgb[~inner]
    return out

def encode(rgb, transparent):
    v = (to555(rgb) & 0x7bff) | 0x8000
    v[transparent] = 0
    return [int(q) for q in v.flatten()]

def new_xdt(name, x, q=0):
    """Return (new XDT bytes, [(key, japanese rgb, english rgb)])."""
    done = []
    # one card at a time, last chunk first so earlier offsets stay valid
    for k, o, st, w, h in sorted(pictures(x), reverse=True):
        key = (name[:5], k)
        if key not in CARDS: continue
        rgb, tr = read_card(x, st, w, h)
        en = redraw(rgb, tr, *lines(key), q=q)
        stream = xdtimg.encode(encode(en, tr), w, h)
        if x[o:o + 2] == b'\x80\x31':
            x = xdtimg.replace_image(x, o, stream)
        else:
            t, ents = xdtimg.chunk_table(x)
            j = [e[0] for e in ents].index(o); s = ents[j][1]
            newch = x[o:o + 8] + bytes(stream) + b'\0' * (-len(stream) % 4)
            delta = len(newch) - s
            out = bytearray(x[:o] + newch + x[o + s:])
            for jj, (oo, ss, ff) in enumerate(ents):
                out[t + 8 * jj:t + 8 * jj + 8] = struct.pack('>II', (oo + delta if oo > o else oo) | ff,
                                                             len(newch) if jj == j else ss)
            x = bytes(out)
        done.append((key, rgb, en))
    return x, done

def files():
    return sorted({k[0] + '.XDT' for k in CARDS})

def apply(img, read_file):
    import iso, dpk, dpkpatch
    lba = {p: l for p, l, _ in iso.files(img)}['NAUTS/DATA.DPK']
    _, fs = dpk.read(read_file(img, 'NAUTS/DATA.DPK'))
    fs = dict(fs); n = 0
    for f in files():
        for q in (0, 1, 2):
            nx, done = new_xdt(f, fs[f], q)
            try: dpkpatch.replace(img, lba, f, nx); break
            except ValueError:
                if q == 2: raise
        n += len(done)
    assert n == len(CARDS), (n, len(CARDS))
    return n

if __name__ == '__main__':
    if sys.argv[1] == '--preview':
        D, outp = sys.argv[2], sys.argv[3]
        tiles = []
        for f in files():
            x = open(os.path.join(D, f), 'rb').read()
            nx, done = new_xdt(f, x)
            for key, jp, en in sorted(done):
                # check the round trip through the new file
                pic = [p for p in pictures(nx) if p[0] == key[1]][0]
                back, _ = read_card(nx, pic[2], pic[3], pic[4])
                tiles.append((key, jp, back, len(x), len(nx)))
        cols = 4; cw, ch = 100, 76
        sheet = Image.new('RGB', (cols * cw, ((len(tiles) + cols - 1) // cols) * ch), (30, 30, 30))
        dr = ImageDraw.Draw(sheet)
        for i, (key, jp, en, a, b) in enumerate(tiles):
            X, Y = (i % cols) * cw, (i // cols) * ch
            dr.text((X, Y), '%s_%d' % key, fill=(255, 255, 0))
            sheet.paste(Image.fromarray(jp), (X, Y + 11)); sheet.paste(Image.fromarray(en), (X, Y + 11 + jp.shape[0] + 2))
        sheet.resize((sheet.width * 3, sheet.height * 3), Image.NEAREST).save(outp)
        print(len(tiles), 'cards')
