"""Draw the English proofreading articles onto the manuscript-grid pages and build new XDTs.
  python3 draw_articles.py DATA_DIR ARTICLES_PY OUT_DIR [PNG_DIR]
DATA_DIR holds the original S06xx.XDT; ARTICLES_PY is articles_en/articles_en.py ({typo|fix} markup).
Writes OUT_DIR/S06xx.XDT (main page, resized red-ink patches, moved picture records and hit polygons)
and, when PNG_DIR is given, preview PNGs there. Text is drawn as proportional English over the grid
lines, one line per grid row, as Craig chose."""
import sys, os, re, struct, importlib.util
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import xdtimg, articles

W, H = 288, 144
L, R = 8, 278                 # left / right border lines
TX0, TX1 = 11, 276            # writable x range
INK = np.array([16, 8, 8])
RED = np.array([240, 48, 40])
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'LiberationSerif-Regular.ttf')
SIZE = 11
BLOT = '■'

def load_articles(path):
    s = importlib.util.spec_from_file_location('articles_en', path)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m.ARTICLES

def grid_phase(a):
    g = (a[:, :, 1].astype(int) - a[:, :, 0] > 8)
    ys = [y for y in range(H) if g[y].sum() > 150]
    for y in ys:                                  # first y with a partner line 2 below and 12 below that
        if y + 2 in ys and y + 14 in ys: return y % 14
    raise ValueError('no grid')

def blank_page(main, donor):
    """Copy of main with every text band replaced by the blank grid row from donor (S0641, rows 72-82)."""
    p = grid_phase(main)
    out = main.copy()
    for y in range(H):
        k = (y - p) % 14
        out[y, R + 2:] = donor[69 + k, R + 2:]
        if 3 <= k <= 13:
            out[y, L + 1:] = donor[69 + k, L + 1:]
    return out, p

def bands(p):
    tops = [p + 3 + 14 * k for k in range(-1, 11)]
    return [t for t in tops if t >= 0 and t + 9 <= H]

class Typeset:
    def __init__(self, size=SIZE):
        self.f = ImageFont.truetype(FONT, size)
        self.size = size
    def width(self, s):
        if BLOT in s:
            return sum(self.width(q) for q in s.split(BLOT)) + self.blot_w() * s.count(BLOT)
        return self.f.getlength(s)
    def blot_w(self): return self.f.getlength('o')
    def mask(self, s, w=None):
        """Alpha mask (h=11) of s, starting at x=0; ink blots for BLOT."""
        ww = int(np.ceil(self.width(s))) + 2
        im = Image.new('L', (ww, 11), 0)
        d = ImageDraw.Draw(im)
        x = 0.0
        for i, part in enumerate(s.split(BLOT)):
            if i:
                bw = self.blot_w()
                d.ellipse([x - 0.5, 1, x + bw + 0.5, 9], fill=255)
                d.ellipse([x + bw - 1, 6, x + bw + 1.5, 9], fill=255)
                x += bw
            d.text((x, 8), part, font=self.f, fill=255, anchor='ls')
            x += self.f.getlength(part)
        a = np.array(im).astype(float) / 255
        if w is not None and w < a.shape[1]:
            a = np.array(Image.fromarray((a * 255).astype(np.uint8)).resize((w, 11), Image.LANCZOS)).astype(float) / 255
        return a

def tokens(para):
    """[(text, typo_index or None, fix)] words; typo spans stay whole. Title ends at '\\n'."""
    out, n = [], 0
    for m in re.finditer(r'\{([^|}]*)\|([^}]*)\}|\n|[^\s{]+|[ ]+', para):
        t = m.group(0)
        if m.group(1) is not None:
            out.append((m.group(1), 'T', m.group(2)))
        elif t == '\n': out.append(('\n', None, None))
        elif t.strip(): out.append((t, None, None))
        else: out.append((' ', None, None))
    # glue punctuation directly after a typo span or before it into the same line unit
    return out

def layout(para, ts, nb):
    """Greedy wrap. Returns lines [[(x, text, kind, fix)]], or None if it needs more than nb lines."""
    toks = tokens(para)
    sp = ts.width(' ')
    lines, cur, x = [], [], TX0 + (0 if '\n' in para else 8)
    units, i = [], 0
    while i < len(toks):                       # build units: words joined to adjacent typo/punct w/o space
        u = [toks[i]]; i += 1
        while i < len(toks) and toks[i][0] not in (' ', '\n') and u[-1][0] not in (' ', '\n'):
            u.append(toks[i]); i += 1
        units.append(u)
    def uw(u):
        w = 0
        for t, k, f in u:
            if k == 'T':
                tw = ts.width(t) if t.strip() else 0
                fw = ts.width(f) if f else 0
                w += max(tw, 0.8 * fw if t.strip() else fw + 4)
            else: w += ts.width(t)
        return w
    first_body = True
    title = '\n' in para
    for u in units:
        if u[0][0] == '\n':
            lines.append(cur); cur = []; x = TX0 + 8; continue
        if u[0][0] == ' ':
            if cur: x += sp
            continue
        w = uw(u)
        if cur and x + w > TX1:
            lines.append(cur); cur = []; x = TX0
        for t, k, f in u:
            if k == 'T':
                tw = ts.width(t) if t.strip() else 0
                fw = ts.width(f) if f else 0
                slot = max(tw, 0.8 * fw if t.strip() else fw + 4)
                cur.append((x, t, 'T', f, slot)); x += slot
            else:
                cur.append((x, t, None, None, ts.width(t))); x += ts.width(t)
    if cur: lines.append(cur)
    return lines if len(lines) <= nb else None

def paint(img, mask, x0, y0, colour):
    h, w = mask.shape
    xi = int(round(x0))
    for yy in range(h):
        y = y0 + yy
        if not 0 <= y < H: continue
        for xx in range(w):
            x = xi + xx
            if not 0 <= x < W: continue
            a = round(mask[yy, xx] * 4) / 4
            if a: img[y, x] = (img[y, x] * (1 - a) + colour * a).astype(np.uint8)

def render_page(main, donor, para, size=SIZE):
    blank, p = blank_page(main, donor)
    bt = bands(p)
    for s in (size, size - 0.5, size - 1):
        ts = Typeset(s)
        lines = layout(para, ts, len(bt))
        if lines: break
    else:
        raise ValueError('does not fit: %d chars' % len(para))
    page = blank.copy()
    typos, typo_ink = [], []
    for li, line in enumerate(lines):
        y0 = bt[li]
        for x, t, k, f, slot in line:
            if k == 'T':
                if t.strip(): typo_ink.append((ts.mask(t), x, y0))
                typos.append(dict(x=x, w=slot, y=y0, line=li, typo=t, fix=f))
            else:
                paint(page, ts.mask(t), x, y0, INK)
    base = page.copy()                     # every word except the typos
    for m_, x_, y_ in typo_ink: paint(page, m_, x_, y_, INK)
    used = dict(lines=len(lines), last_x=max(x + s for x, t, k, f, s in lines[-1]), size=ts.size, bands=bt)
    return page, base, typos, used, ts

def patch(page, base, ty, ts):
    """Red-ink correction picture and its rect for one typo."""
    x0 = int(np.floor(ty['x'])) - 1
    x1 = int(np.ceil(ty['x'] + ty['w'])) + 1
    y0 = ty['y'] - 1
    w, h = max(x1 - x0, 6), 13
    w += w & 1                                      # the game draws patches with even widths only
    x0 = max(0, min(x0, W - w))
    img = page.copy()
    t, f = ty['typo'], ty['fix']
    if not f:                                       # deletion: strike through in red
        img[ty['y'] + 5, int(ty['x']):int(np.ceil(ty['x'] + ty['w']))] = RED
        img[ty['y'] + 4, int(ty['x']):int(np.ceil(ty['x'] + ty['w']))] = (img[ty['y'] + 4, int(ty['x']):int(np.ceil(ty['x'] + ty['w']))] * 0.5 + RED * 0.5).astype(np.uint8)
    else:
        img[y0:y0 + h, x0:x0 + w] = base[y0:y0 + h, x0:x0 + w]
        fw = int(np.ceil(ts.width(f))) + 1
        avail = x1 - x0 - 1
        m = ts.mask(f, w=min(fw, avail) if fw > avail else None)
        paint(img, m, x0 + 1 + max(0, (avail - m.shape[1]) // 2) if fw <= avail else x0 + 1, ty['y'], RED)
    uy = ty['y'] + 11
    if uy < H: img[uy, x0 + 1:x0 + w - 1] = RED
    return img[y0:y0 + h, x0:x0 + w].copy(), (x0, y0, w, h)

def outside_polygon(used):
    """The 0x472 region: the page minus the text block (traced like the original, with a slit)."""
    bt = used['bands']
    n = used['lines']
    T = max(0, bt[0] - 3)
    yl = min(H - 1, bt[n - 1] + 11)
    yp = bt[n - 2] + 11 if n > 1 else T
    xe = min(R, int(np.ceil(used['last_x'])) + 2)
    pts = [(L, T), (L, yl), (xe, yl), (xe, yp), (R, yp), (R, T), (L + 1, T)]
    if T: pts.append((L + 1, 0))
    pts += [(W - 1, 0), (W - 1, H - 1), (0, H - 1), (0, 0), (L, 0)]
    if not T: pts.pop()
    return pts

def poly_chunk(old, pts):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    body = old[:24] + struct.pack('>4H', min(xs), min(ys), max(xs), max(ys))
    body += struct.pack('>I', len(pts)) + b''.join(struct.pack('>HH', *p) for p in pts)
    return body + b'\0' * (-len(body) % 4)

def rect_pts(x, y, w, h):
    return [(x, y), (x, y + h), (x + w, y + h), (x + w, y), (x, y)]

def replace_raw(x, chunk_off, newch):
    t, ents = xdtimg.chunk_table(x)
    k = [e[0] for e in ents].index(chunk_off)
    o, s, fl = ents[k]
    delta = len(newch) - s
    out = bytearray(x[:o] + newch + x[o + s:])
    for j, (oo, ss, ff) in enumerate(ents):
        out[t + 8 * j:t + 8 * j + 8] = struct.pack('>II', (oo + delta if oo > o else oo) | ff, len(newch) if j == k else ss)
    return bytes(out)

def to_vdp(img):
    a = img.astype(np.uint16)
    v = ((a[:, :, 2] >> 3) << 10) | ((a[:, :, 1] >> 3) << 5) | (a[:, :, 0] >> 3) | 0x8000
    v = v & 0xfbff | 0x8000          # blue LSB is never stored
    return [int(q) for q in v.flatten()]

def build_file(x, page, patches, hits, outside):
    """patches: {record_id: (img, rect)}; hits: {poly_id: rect}."""
    # main picture
    ims = articles.images(x)
    o = ims[0][0]
    x = xdtimg.replace_image(x, o, xdtimg.encode(to_vdp(page), W, H))
    # patch pictures, in record order
    for rid, (img, (rx, ry, rw, rh)) in patches.items():
        recs = articles.records(x)
        ims = articles.images(x)
        lab = 'p%04x' % rid
        o = [im for im in ims if im[4] == lab][0][0]
        stream = xdtimg.encode(to_vdp(img), rw, rh)
        if x[o:o + 2] == b'\x80\x31':
            x = xdtimg.replace_image(x, o, stream)
        else:
            x = replace_raw(x, o, x[o:o + 8] + bytes(stream) + b'\0' * (-len(stream) % 4))
        ro = [r[0] for r in recs if r[1] == rid][0]
        x = x[:ro + 12] + struct.pack('>4H', rx, ry, rw, rh) + x[ro + 20:]
    # polygons (re-read the chunk table after each change: later offsets move)
    n = len(xdtimg.chunk_table(x)[1])
    done = set()
    for k in range(n):
        o, s, fl = xdtimg.chunk_table(x)[1][k]
        if x[o:o + 2] != b'\x80\x01': continue
        pid = struct.unpack('>H', x[o + 20:o + 22])[0]
        if pid == 0x472:
            new = poly_chunk(x[o:o + s], outside)
        elif pid in hits:
            new = poly_chunk(x[o:o + s], rect_pts(*hits[pid]))
        else:
            raise ValueError('unexpected polygon %x' % pid)
        x = replace_raw(x, o, new); done.add(pid)
    assert done == set(hits) | {0x472}, (done, hits)
    return x

def main(data_dir, art_py, out_dir, png_dir=None):
    os.makedirs(out_dir, exist_ok=True)
    if png_dir: os.makedirs(png_dir, exist_ok=True)
    donor = np.array(Image.open(_png(data_dir, 'S0641')).convert('RGB')) if False else None
    d641 = open(os.path.join(data_dir, 'S0641.XDT'), 'rb').read()
    o, st, w, h, _ = articles.images(d641)[0]
    donor = _rgb(xdtimg.decode(d641, W, H, st)[0])
    report = []
    for a in load_articles(art_py):
        hit_ids = []
        for fi, (fid, para) in enumerate(zip(a['files'], a['paras'])):
            f = 'S%04X.XDT' % fid
            x = open(os.path.join(data_dir, f), 'rb').read()
            o, st, w, h, _ = articles.images(x)[0]
            main_img = _rgb(xdtimg.decode(x, W, H, st)[0])
            page, base, typos, used, ts = render_page(main_img, donor, para)
            recs = [r for r in articles.records(x)]
            t, ents = xdtimg.chunk_table(x)
            polys = [struct.unpack('>H', x[o + 20:o + 22])[0] for o, s, fl in ents if x[o:o + 2] == b'\x80\x01']
            polys = [p for p in polys if p != 0x472]
            assert len(recs) == len(typos) == len(polys), (f, len(recs), len(typos), len(polys))
            patches, hits = {}, {}
            for ty, r, pid in zip(typos, recs, polys):
                img, rect = patch(page, base, ty, ts)
                patches[r[1]] = (img, rect)
                hx, hy, hw, hh = rect
                if hw < 16: hx, hw = max(0, hx - (16 - hw) // 2), 16
                hits[pid] = (hx, max(0, ty['y'] - 2), hw, 14)   # the whole grid row
                report.append((a['n'], f, ty['typo'], ty['fix'], hex(r[1]), hex(pid), rect))
            nx = build_file(x, page, patches, hits, outside_polygon(used))
            open(os.path.join(out_dir, f), 'wb').write(nx)
            print(f, 'lines %d/%d size %.1f' % (used['lines'], len(used['bands']), used['size']), len(x), '->', len(nx))
            if png_dir:
                Image.fromarray(page).save(os.path.join(png_dir, f[:-4] + '_main.png'))
                fin = page.copy()
                for img, (rx, ry, rw, rh) in patches.values(): fin[ry:ry + rh, rx:rx + rw] = img
                Image.fromarray(fin).save(os.path.join(png_dir, f[:-4] + '_solved.png'))
    if png_dir:
        with open(os.path.join(png_dir, 'typos.tsv'), 'w') as fo:
            fo.write('article\tfile\ttypo\tfix\trecord\thit\trect\n')
            for r in report: fo.write('\t'.join(map(str, r)) + '\n')

def _rgb(pix):
    a = np.array(pix, dtype=np.uint16).reshape(H, W)
    return np.dstack([(a & 31) << 3, ((a >> 5) & 31) << 3, ((a >> 10) & 31) << 3]).astype(np.uint8)

def _png(*a): return None

if __name__ == '__main__':
    main(*sys.argv[1:])
