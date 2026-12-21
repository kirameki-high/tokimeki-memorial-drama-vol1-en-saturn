"""Vol. 1 name-entry tab buttons (SHOTPAC.DPK/NENTCH1S.PAC): 漢字/かな/カナ/記号 -> Kanji/ABC/Kana/Sym.
Each button is a 48x24 4bpp sprite stored uncompressed: a 16-colour table (0x20 bytes, little-endian 555)
then 0x240 bytes of pixels. Eight sprites (normal and selected) start at 0x840, 0x260 apart."""
import os, numpy as np
from PIL import Image, ImageDraw, ImageFont

FIRST, STEP, W, H = 0x840, 0x260, 48, 24
LABELS = ['ABC', 'ABC', 'Kanji', 'Kanji', 'Kana', 'Kana', 'Sym', 'Sym']   # かな page holds the Latin letters
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'DejaVuSans-Bold.ttf')
TEXT = (6, 17, 8, 34)                       # y0, y1, x0, x1 of the label area inside the oval (oval is x 0-41)

def read(d, k):
    a = FIRST + k * STEP
    lut = np.frombuffer(d[a - 0x20:a], '<u2')
    raw = np.frombuffer(d[a:a + W * H // 2], np.uint8).reshape(H, W // 2)
    idx = np.zeros((H, W), np.uint8); idx[:, 0::2] = raw >> 4; idx[:, 1::2] = raw & 15
    return lut, idx

def label_mask(text):
    for size in (10, 9, 8, 7):
        S = 4; im = Image.new('L', (W * S, H * S)); dr = ImageDraw.Draw(im)
        f = ImageFont.truetype(FONT, size * S)
        if f.getlength(text) <= (TEXT[3] - TEXT[2] - 1) * S: break
    dr.text(((TEXT[2] + TEXT[3]) * S / 2, (TEXT[0] + TEXT[1]) * S / 2), text, font=f, fill=255, anchor='mm')
    return np.array(im.resize((W, H), Image.BOX)) >= 110

def relabel(d, k, text):
    lut, idx = read(d, k)
    y0, y1, x0, x1 = TEXT
    region = idx[y0:y1, x0:x1]
    edge = set(np.unique(np.hstack([idx[y0:y1, :x0], idx[y0:y1, x1:]])).tolist())
    vals, cnt = np.unique(region, return_counts=True)
    face = int(vals[np.argmax(cnt)])                     # the flat face colour
    inks = [(c, int(v)) for v, c in zip(vals, cnt) if int(v) not in edge and int(v) != face]
    ink = max(inks)[1]                                   # the label colour: used nowhere off the face
    new = idx.copy()
    for y in range(y0, y1):
        for x in range(x0, x1):
            if new[y, x] == ink:
                nb = [int(idx[y, xx]) for xx in range(x - 3, x + 4) if 0 <= xx < W and idx[y, xx] != ink]
                new[y, x] = max(set(nb), key=nb.count) if nb else face
    m = label_mask(text)
    new[m & (np.arange(H)[:, None] >= y0) & (np.arange(H)[:, None] < y1)] = ink
    return new

def pack(idx):
    return ((idx[:, 0::2] << 4) | idx[:, 1::2]).astype(np.uint8).tobytes()

def build(d):
    out = bytearray(d)
    for k, t in enumerate(LABELS):
        a = FIRST + k * STEP
        out[a:a + W * H // 2] = pack(relabel(d, k, t))
    no_buttons(d, out)
    assert len(out) == len(d)
    return bytes(out)

# OK!/NG! confirm buttons: 40x30 4bpp sprites 8 (OK!), 9 (OK! selected), 10 (NG!), 11 (NG! selected).
# "NG!" (Japanese for "no good") becomes "NO!": the G (rows 10-19, columns 16-25) is replaced
# by the O of the matching OK! button (columns 7-16), which uses the same colour table.
BTN = {8: 0x1b40, 9: 0x1db8, 10: 0x2030, 11: 0x22a8}
BW, BH = 40, 30

def _btn(d, k):
    a = BTN[k]; raw = np.frombuffer(bytes(d[a:a + BW * BH // 2]), np.uint8).reshape(BH, BW // 2)
    idx = np.zeros((BH, BW), np.uint8); idx[:, 0::2] = raw >> 4; idx[:, 1::2] = raw & 15
    return idx, bytes(d[a - 0x20:a])

def no_buttons(d, out):
    for ok, ng in ((8, 10), (9, 11)):
        i_ok, lut_ok = _btn(d, ok); i_ng, lut_ng = _btn(d, ng)
        assert lut_ok == lut_ng
        i_ng = i_ng.copy(); i_ng[10:20, 16:26] = i_ok[10:20, 7:17]
        a = BTN[ng]; out[a:a + BW * BH // 2] = pack(i_ng)

def preview(d, path, scale=5):
    ims = []
    for k in range(len(LABELS)):
        lut, idx = read(d, k); a5 = lut[idx]
        ims.append(np.dstack([(a5 & 31) << 3, ((a5 >> 5) & 31) << 3, ((a5 >> 10) & 31) << 3]).astype(np.uint8))
    Image.fromarray(np.hstack(ims)).resize((W * len(ims) * scale, H * scale), Image.NEAREST).save(path)

def apply(img, read_file):
    import iso, dpk, dpkpatch
    lba = {p: l for p, l, _ in iso.files(img)}['NAUTS/SHOTPAC.DPK']
    _, fs = dpk.read(read_file(img, 'NAUTS/SHOTPAC.DPK'))
    dpkpatch.replace(img, lba, 'NENTCH1S.PAC', build(dict(fs)['NENTCH1S.PAC']))
    return 1

if __name__ == '__main__':
    import sys
    d = open(sys.argv[1], 'rb').read()
    preview(build(d), sys.argv[2])
