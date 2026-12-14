"""Redraw the speaker name tabs (NAMEIDn.DAT / CHNGIDn.DAT): 32-byte grey palette + 34 tiles of 40x15 px, 4bpp.
Usage: nametabs.py src.DAT tabs.tsv column(2=NAMEID,3=CHNGID) out.DAT preview.png"""
import sys
from PIL import Image, ImageDraw, ImageFont
import os
_FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
FONTS = [(os.path.join(_FD, 'LiberationSans-Bold.ttf'), s) for s in (10, 9)] + \
        [(os.path.join(_FD, 'LiberationSans-Regular.ttf'), s) for s in (9, 8)]
W, H, N, INNER = 40, 15, 34, 36

def tile(text):
    for path, size in FONTS:
        f = ImageFont.truetype(path, size)
        if f.getlength(text) <= INNER: break
    im = Image.new('L', (W, H), 0)
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, W - 1, H - 1], outline=255)
    tw = f.getlength(text); bb = f.getbbox('Ag')
    x = (W - tw) / 2; y = (H - (bb[3] - bb[1])) / 2 - bb[1]
    dr.text((round(x), round(y)), text, fill=255, font=f)
    return [min(15, (p + 8) // 17) for p in im.get_flattened_data()]

def build(src, names):
    return build_bytes(open(src, 'rb').read(), names)

def build_bytes(src_bytes, names):
    d = bytearray(src_bytes)
    for t, text in names.items():
        px = tile(text)
        d[32 + t * 300:32 + (t + 1) * 300] = bytes((px[i] << 4) | px[i + 1] for i in range(0, len(px), 2))
    return bytes(d)

def preview(data, path):
    px = []
    for b in data[32:]: px += [b >> 4, b & 15]
    im = Image.new('L', (W, H * N)); im.putdata([p * 17 for p in px[:W * H * N]])
    cols = Image.new('L', ((W + 6) * 3, H * 12), 60)
    for t in range(N): cols.paste(im.crop((0, t * H, W, (t + 1) * H)), ((t // 12) * (W + 6), (t % 12) * H))
    cols.resize((cols.width * 4, cols.height * 4), Image.NEAREST).save(path)

if __name__ == '__main__':
    src, tsv, col, out, prev = sys.argv[1:6]; col = int(col)
    names = {}
    for l in open(tsv, encoding='utf-8'):
        if l.startswith('#') or not l.strip(): continue
        r = l.rstrip('\n').split('\t')
        names[int(r[0])] = r[col] if len(r) > col and r[col] else r[2]
    data = build(src, names); open(out, 'wb').write(data); preview(data, prev)
