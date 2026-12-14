"""Vol. 1 graphics and menu data (applied to the patched image in place; every file keeps its size)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iso, dpk, dpkpatch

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

def apply(img, read_file):
    n = 0
    lba = {p: l for p, l, _ in iso.files(img)}['NAUTS/SHOTPAC.DPK']
    _, fs = dpk.read(read_file(img, 'NAUTS/SHOTPAC.DPK'))
    for name, data in fs:
        if name.startswith('DIC') and name.endswith('.TXT'):
            dpkpatch.replace(img, lba, name, latin_page(data)); n += 1
    return n
