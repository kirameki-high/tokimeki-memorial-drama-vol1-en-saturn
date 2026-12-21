"""Vol. 1 graphics and menu data (applied to the patched image in place; every file keeps its size)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iso, dpk, dpkpatch
import numpy as np

# ------------------------------------------------ name entry: Latin letters on the かな page (!!平, 7 rows of 15)
LATIN_ROWS = ['ＡＢＣＤＥ　ＦＧＨＩＪ　ＫＬＭ', 'ＮＯＰＱＲ　ＳＴＵＶＷ　ＸＹＺ', 'ａｂｃｄｅ　ｆｇｈｉｊ　ｋｌｍ',
              'ｎｏｐｑｒ　ｓｔｕｖｗ　ｘｙｚ', '０１２３４　５６７８９　－．', '', '']

PLAIN_ROWS = ['ＡＢＣＤＥＦＧＨＩＪＫＬＭ', 'ＮＯＰＱＲＳＴＵＶＷＸＹＺ', 'ａｂｃｄｅｆｇｈｉｊｋｌｍ',
              'ｎｏｐｑｒｓｔｕｖｗｘｙｚ', '０１２３４５６７８９－．']

def latin_page(orig):
    """Same byte length; keeps the page's own grid (DIC.TXT has 6 rows of 16, the others 7 rows of 15)."""
    i = orig.find('!!平'.encode('cp932')); j = orig.find(b'!!', i + 2)
    rows = orig[i:j].decode('cp932').split('\n')
    k = next(n for n, r in enumerate(rows) if r.endswith('$'))
    grid = rows[1:k]; w = len(grid[0])
    assert rows[0] == '!!平' and all(len(r) == w for r in grid), rows
    lat = LATIN_ROWS if w == 15 and len(grid) == 7 else PLAIN_ROWS
    assert len(lat) <= len(grid) and max(map(len, lat)) <= w
    new = '\n'.join(['!!平'] + [(lat[n] if n < len(lat) else '').ljust(w, '\u3000') for n in range(len(grid))] + rows[k:])
    nb = new.encode('cp932'); assert len(nb) == j - i, (len(nb), j - i)
    return orig[:i] + nb + orig[j:]

# ------------------------------------------------ title screen: translation version, bottom right (for testing)
VERSION_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'translations', 'VERSION')

def title_version(orig, text):
    from PIL import Image, ImageDraw, ImageFont
    import gfx_en
    a = gfx_en.rgb_read(orig)
    h, w = a.shape
    S = 4
    lay = Image.new('L', (w * S, h * S), 0)
    f = ImageFont.truetype(os.path.join(gfx_en.FD, 'DejaVuSans-Bold.ttf'), 8 * S)
    ImageDraw.Draw(lay).text(((w - 6) * S, (h - 5) * S), text, font=f, fill=255, anchor='rs')
    al = np.array(lay.resize((w, h), Image.LANCZOS)).astype(np.float32)[..., None] / 255
    rgb = gfx_en.from555(a & 0x7fff).astype(np.float32)
    col = np.array([150, 150, 160], np.float32)          # grey, like the copyright line
    out = np.clip(rgb * (1 - al) + col * al, 0, 255).astype(np.uint8)
    return gfx_en.rgb_write(orig, gfx_en.to555(out) | (a & 0x8000))

def apply(img, read_file):
    n = 0
    if os.path.exists(VERSION_FILE):
        ver = open(VERSION_FILE).read().strip()
        ilba = {p: l for p, l, _ in iso.files(img)}['NAUTS/IMAGES.DPK']
        _, ims = dpk.read(read_file(img, 'NAUTS/IMAGES.DPK'))
        dpkpatch.replace(img, ilba, 'NTITLE.RGB', title_version(dict(ims)['NTITLE.RGB'], 'English ' + ver)); n += 1
    import nametabs1
    n += nametabs1.apply(img, read_file)              # name-entry tab buttons in English
    lba = {p: l for p, l, _ in iso.files(img)}['NAUTS/SHOTPAC.DPK']
    _, fs = dpk.read(read_file(img, 'NAUTS/SHOTPAC.DPK'))
    for name, data in fs:
        if name.startswith('DIC') and name.endswith('.TXT'):
            dpkpatch.replace(img, lba, name, latin_page(data)); n += 1
    return n
