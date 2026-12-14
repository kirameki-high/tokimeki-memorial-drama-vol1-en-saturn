"""English graphics for Tabidachi no Uta: title subtitle, Konami credit (TELOP), cast cards (CRD*.TIM),
name-entry tab buttons (NAME.MSP). Every file keeps its size, so each goes back in place with dpkpatch.
usage: gfx_en.py IMAGE.bin            patch a build copy in place
       gfx_en.py --preview DIR IMAGE   write PNG previews only"""
import sys, struct, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iso, dpkpatch

FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts') + '/'
SANS_B = FD + 'LiberationSans-Bold.ttf'
SANS = FD + 'LiberationSans-Regular.ttf'
SERIF_BI = FD + 'LiberationSerif-BoldItalic.ttf'
DEJ_B = FD + 'DejaVuSans-Bold.ttf'

# ---------------------------------------------------------------- disc access
def dpk_lba(img, name):
    for p, l, s in iso.files(img):
        if p.endswith('/' + name): return l
    raise KeyError(name)

def dpk_get(img, dpk, name):
    base = dpk_lba(img, dpk) * 2048
    n = struct.unpack('>I', dpkpatch.read_iso(img, base, 0x20)[12:16])[0]
    ents = dpkpatch.read_iso(img, base + 0x20, 24 * n)
    for i in range(n):
        e = ents[24 * i:24 * i + 24]
        if e[:12].rstrip(b'\0').decode() == name:
            off, size = struct.unpack('>II', e[12:20])
            return dpkpatch.read_iso(img, base + off, size)
    raise KeyError(name)

def dpk_put(img, dpk, name, data):
    return dpkpatch.replace(img, dpk_lba(img, dpk), name, data)

# ---------------------------------------------------------------- pixel helpers
def to555(rgb):                       # HxWx3 uint8 -> 15-bit BGR555 (Saturn/PS order: R low)
    r, g, b = [(rgb[..., k].astype(np.uint16) >> 3) for k in range(3)]
    return r | (g << 5) | (b << 10)

def from555(a):
    a = a.astype(np.uint32)
    return np.dstack([(a & 31) << 3, ((a >> 5) & 31) << 3, ((a >> 10) & 31) << 3]).astype(np.uint8)

def inpaint(rgb, mask, iters=400):
    """Fill mask pixels by repeated neighbour averaging (fine for the soft, blurred backdrops used here)."""
    out = rgb.astype(np.float32).copy(); m = mask.astype(bool)
    known = (~m).astype(np.float32)
    out[m] = 0
    for _ in range(iters):
        acc = np.zeros_like(out); w = np.zeros(known.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(np.roll(out * known[..., None], dy, 0), dx, 1)
            w += np.roll(np.roll(known, dy, 0), dx, 1)
        upd = m & (w > 0)
        out[upd] = acc[upd] / w[upd][:, None]
        known = np.where(upd, 1.0, known)
    return np.clip(out, 0, 255).astype(np.uint8)

def dilate(m, r=1):
    o = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            o |= np.roll(np.roll(m, dy, 0), dx, 1)
    return o

def text_layer(size, items):
    """items: (xy, text, font, size, fill, anchor). Returns RGBA image."""
    im = Image.new('RGBA', size, (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for xy, t, f, s, fill, anchor in items:
        d.text(xy, t, font=ImageFont.truetype(f, s), fill=fill, anchor=anchor)
    return im

def fit_font(text, font, size, maxw):
    while size > 6 and ImageFont.truetype(font, size).getlength(text) > maxw: size -= 1
    return size

# ---------------------------------------------------------------- .RGB (big-endian 555, 20-byte header)
def rgb_read(d):
    w, h = struct.unpack('>HH', d[16:20])
    return np.frombuffer(d[20:20 + w * h * 2], dtype='>u2').reshape(h, w).copy()

def rgb_write(orig, a):
    return orig[:20] + a.astype('>u2').tobytes() + orig[20 + a.size * 2:]

def telop(orig):
    """制作・著作 / コナミ株式会社 -> Produced by / Konami Co., Ltd."""
    a = rgb_read(orig); rgb = from555(a)
    lum = rgb.astype(int).sum(2) / 3
    box = np.zeros(a.shape, bool); box[70:125, 55:235] = True
    sat = rgb.max(2).astype(int) - rgb.min(2)
    m = box & (lum > 150) & (sat < 60)
    m = dilate(m, 2) & box
    bg = inpaint(rgb, m)
    im = Image.fromarray(bg).convert('RGBA')
    items = [((144, 86), 'Produced by', SANS_B, 13, (255, 255, 255, 255), 'mm'),
             ((144, 108), 'KONAMI CO., LTD.', SANS_B, 18, (255, 255, 255, 255), 'mm')]
    sh = text_layer(im.size, [((x + 1, y + 1), t, f, s, (0, 0, 40, 200), an) for (x, y), t, f, s, _, an in items])
    sh = sh.filter(ImageFilter.GaussianBlur(0.8))
    im = Image.alpha_composite(im, sh); im = Image.alpha_composite(im, text_layer(im.size, items))
    new = to555(np.asarray(im.convert('RGB')))
    new = np.where(new == 0, 0x8000, new | (a & 0x8000))
    return rgb_write(orig, new), im

def ntitle(orig):
    """Keep the Japanese logo; add the English subtitle under it."""
    a = rgb_read(orig); rgb = from555(a)
    im = Image.fromarray(rgb).convert('RGBA')
    items = [((160, 186), '~ Song of Departure ~', SERIF_BI, 14, (200, 60, 150, 255), 'mm')]
    glow = text_layer(im.size, [(xy, t, f, s, (255, 255, 255, 255), an) for xy, t, f, s, _, an in items])
    glow = glow.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.7))
    im = Image.alpha_composite(im, glow); im = Image.alpha_composite(im, text_layer(im.size, items))
    new = to555(np.asarray(im.convert('RGB'))) | 0x8000
    return rgb_write(orig, new), im

# ---------------------------------------------------------------- TIM
def tim_hdr(d):
    E = '>' if d[:4] == b'\0\0\0\x10' else '<'
    flags = struct.unpack(E + 'I', d[4:8])[0]
    return E, flags

def tim16_read(d):
    E, flags = tim_hdr(d); assert flags & 7 == 2 and not flags & 8
    bl, x, y, w, h = struct.unpack(E + 'IHHHH', d[8:20])
    return E, np.frombuffer(d[20:20 + w * h * 2], dtype=E + 'u2').reshape(h, w).copy()

def tim16_write(orig, a):
    E, _ = tim_hdr(orig)
    return orig[:20] + a.astype(E + 'u2').tobytes() + orig[20 + a.size * 2:]

# Cast cards: white text, grey anti-aliasing against black, 0 = transparent (as the originals).
CAST = {  # file: [(role, actor)] ; romanized per notes/05 glossary
    'CRD01': ('Shiori Fujisaki', 'Mami Kingetsu'),
    'CRD02': ('Miharu Tatebayashi', 'Shiho Kikuchi'),
    'CRD03': ('Nozomi Kiyokawa', 'Ayako Sasaki'),
    'CRD04': ('Mira Kagami', 'Rei Igarashi'),
    'CRD05': ('Megumi Mikihara', 'Mikiko Kurihara'),
    'CRD06': ('Mio Kisaragi', 'Akiko Sekine'),
    'CRD07': ('Saki Nijino', 'Sachiko Sugawara'),
    'CRD08': ('Yuina Himoo', 'Tomoko Naka'),
    'CRD09': ('Ayako Katagiri', 'Masayo Kawaguchi'),
    'CRD10': ('Yuko Asahina', 'Yoko Teppozuka'),
    'CRD11': ('Yukari Koshiki', 'Ayako Kurosaki'),
    'CRD12': ('Yumi Saotome', 'Kurin Yoshiki'),
    'CRD13': ('Suzune Misaki', 'Hoko Kuwashima'),
    'CRD14A': ('Minori Akiho', 'Sakura Tange'),
    'CRD15': ('Rei Ijuin', 'Narumi Tsunoda'),
    'CRD16': ('Yoshio Saotome', 'Yuji Ueda'),
}

def grey_tim(orig, layer):
    """layer: L image (coverage 0..255) -> 16-bit grey with 0 transparent."""
    E, a = tim16_read(orig)
    v = (np.asarray(layer).astype(np.uint16) >> 3)
    new = np.where(v == 0, 0, v | (v << 5) | (v << 10))
    return tim16_write(orig, new)

def draw_L(size, items):
    """items: (xy, text, font, size[, maxw]). Text wider than maxw is squeezed horizontally."""
    im = Image.new('L', size, 0)
    for it in items:
        (x, y), t, f, s = it[:4]; maxw = it[4] if len(it) > 4 else size[0] - x
        fo = ImageFont.truetype(f, s); l, tp, r, b = fo.getbbox(t)
        g = Image.new('L', (r + 2, b + 2), 0); ImageDraw.Draw(g).text((0, 0), t, font=fo, fill=255)
        if g.width > maxw: g = g.resize((maxw, g.height), Image.LANCZOS)
        im.paste(Image.fromarray(np.maximum(np.asarray(im.crop((x, y, x + g.width, y + g.height))), np.asarray(g))), (x, y))
    return im

def cast_card(name, orig):
    E, a = tim16_read(orig); h, w = a.shape
    if name == 'CRD00':
        L = draw_L((w, h), [((0, 0), 'Cast', SANS_B, 16)])
    elif name in CAST:
        role, actor = CAST[name]
        L = draw_L((w, h), [((0, 2), role, SANS_B, 13), ((10, 23), actor, SANS_B, 18)])
    elif name == 'CRD17':   # two small entries side by side
        L = draw_L((w, h), [((0, 0), 'Toru Sawatari', SANS_B, 11), ((6, 16), 'Shinichiro Miki', SANS_B, 13),
                            ((120, 0), 'Tomomi', SANS_B, 11), ((126, 16), 'Ryoka Yuzuki', SANS_B, 13)])
    elif name == 'CRD18':
        L = draw_L((w, h), [((0, 2), 'Drama Club President', SANS_B, fit_font('Drama Club President', SANS_B, 13, w - 1)),
                            ((10, 23), 'Kenji Nojima', SANS_B, 18),
                            ((10, 76), 'Masayoshi Sato', SANS_B, 18), ((10, 99), 'Takahiro Sakurai', SANS_B, 18),
                            ((10, 122), 'Takayuki Yamaguchi', SANS_B, 18)])
    elif name == 'CRD21':
        L = draw_L((w, h), [((0, 2), 'Mie Kuribayashi', SANS_B, 13), ((10, 23), 'Mie Kuribayashi', SANS_B, 18)])
    else:
        return None, None
    if name == 'CRD21':   # right-align the last line
        L2 = Image.new('L', (w, h), 0); d = ImageDraw.Draw(L2)
        L2.paste(L.crop((0, 0, w, 48)), (0, 0))
        f = ImageFont.truetype(SANS_B, 10); d.text((w - 2, 52), '(special guest)', font=f, fill=255, anchor='ra')
        L = L2
    return grey_tim(orig, L), L

# ---------------------------------------------------------------- NAME.MSP buttons (8bpp CLUT TIMs)
def msp_entries(d):
    n = struct.unpack('>I', d[4:8])[0]; p = 20 + 40 * n; out = []
    for i in range(n):
        e = d[20 + 40 * i:60 + 40 * i]
        nm = e[:16].rstrip(b'\0').decode(); size = struct.unpack('>I', e[16:20])[0]
        out.append((nm, p, size)); p += size
    return out

def timpal(d):
    """4/8bpp CLUT TIM -> (clut, index array, pixel offset, bpp)."""
    E, flags = tim_hdr(d); assert flags & 8 and flags & 7 in (0, 1)
    bl, x, y, cw, ch = struct.unpack(E + 'IHHHH', d[8:20])
    clut = np.frombuffer(d[20:20 + cw * ch * 2], dtype=E + 'u2')
    p = 8 + bl
    bl2, x, y, w, h = struct.unpack(E + 'IHHHH', d[p:p + 12])
    raw = np.frombuffer(d[p + 12:p + 12 + w * 2 * h], dtype=np.uint8).reshape(h, w * 2)
    if flags & 7 == 1: return clut, raw.copy(), p + 12, 8
    idx = np.zeros((h, w * 4), np.uint8)
    if E == '>': idx[:, 0::2] = raw >> 4; idx[:, 1::2] = raw & 15
    else: idx[:, 0::2] = raw & 15; idx[:, 1::2] = raw >> 4
    return clut, idx, p + 12, 4

def timpal_pack(d, idx, poff, bpp):
    E, _ = tim_hdr(d)
    if bpp == 8: raw = idx.astype(np.uint8)
    elif E == '>': raw = ((idx[:, 0::2] << 4) | idx[:, 1::2]).astype(np.uint8)
    else: raw = ((idx[:, 1::2] << 4) | idx[:, 0::2]).astype(np.uint8)
    out = bytearray(d); out[poff:poff + raw.size] = raw.tobytes(); return bytes(out)

# Labels for the tab buttons. The かな page holds the Latin letters; the other pages stay as they are.
TABS = {'漢字': 'Kanji', 'かな': 'ABC', 'カナ': 'Kana', '記号': 'Sym', '空白': 'Spc'}
BUTTONS = {'na_bg016': '漢字', 'na_bg018': 'かな', 'na_bg019': 'カナ', 'na_bg020': '記号', 'na_bg026': '空白',
           'na_bg028': '漢字', 'na_bg029': 'かな', 'na_bg030': 'カナ', 'na_bg031': '記号', 'na_bg037': '空白'}

# 3x5 / 4x5 pixel font for the tiny button labels
PIX = {
 'A': ['.#.', '#.#', '###', '#.#', '#.#'], 'B': ['##.', '#.#', '##.', '#.#', '##.'], 'C': ['.##', '#..', '#..', '#..', '.##'],
 'K': ['#.#', '#.#', '##.', '#.#', '#.#'], 'S': ['.##', '#..', '.#.', '..#', '##.'],
 'a': ['...', '##.', '.##', '#.#', '.##'], 'n': ['...', '##.', '#.#', '#.#', '#.#'], 'j': ['.#', '..', '.#', '.#', '#.'],
 'i': ['#', '.', '#', '#', '#'], 'y': ['...', '#.#', '#.#', '.##', '##.'], 'm': ['.....', '####.', '#.#.#', '#.#.#', '#.#.#'],
 'p': ['...', '##.', '#.#', '##.', '#..'], 'c': ['...', '.##', '#..', '#..', '.##'], 'e': ['...', '.#.', '###', '#..', '.##'],
}

def pix_text(t):
    rows = [''] * 5
    for k, ch in enumerate(t):
        g = PIX[ch]
        for r in range(5): rows[r] += ('.' if k else '') + g[r]
    return rows

# Text area of each button family (rows y0..y1, columns x0..x1), read off the pixel dumps.
RECTS = {'pill': (4, 17, 7, 28), 'gpill': (4, 17, 7, 28), 'space': (9, 17, 2, 19)}

def relabel_group(ds, labels, rect):
    outs = []
    for d, label in zip(ds, labels):
        clut, idx, poff, bpp = timpal(d)
        lum = from555(clut & 0x7fff).astype(int).sum(2)[0]
        ink = int(np.flatnonzero(clut == 0xa108)[0])
        light = set(np.argsort(-lum)[:2].tolist())            # the two lightest = gloss / letter outline
        dark = set(np.flatnonzero(lum < lum[ink] + 60).tolist())
        new = idx.copy(); h, w = new.shape
        y0, y1, x0, x1 = rect
        for y in range(y0, y1 + 1):
            op = np.flatnonzero(idx[y])
            if len(op) < 6: continue
            L, R = op[0] + 2, op[-1] - 2
            cand = [int(idx[y, x]) for x in list(range(L, max(L, x0))) + list(range(min(R, x1) + 1, R + 1))
                    if int(idx[y, x]) not in dark | light]
            if not cand: cand = [int(new[y - 1, (L + R) // 2])]
            fill = max(set(cand), key=cand.count)
            for x in range(max(L, x0), min(R, x1) + 1): new[y, x] = fill
        rows = pix_text(label); gw = len(rows[0])
        cy = (y0 + y1 + 1) // 2; cx = (x0 + x1 + 1) // 2
        for r in range(5):
            for c in range(gw):
                if rows[r][c] == '#': new[cy - 2 + r, cx - gw // 2 + c] = ink
        outs.append((timpal_pack(d, new, poff, bpp), Image.fromarray(from555(clut[new] & 0x7fff))))
    return outs

FAMILIES = [(['na_bg016', 'na_bg018', 'na_bg019', 'na_bg020'], 'pill'), (['na_bg028', 'na_bg029', 'na_bg030', 'na_bg031'], 'gpill'),
            (['na_bg026'], 'space'), (['na_bg037'], 'space')]

def name_msp(orig):
    d = bytearray(orig); previews = {}
    ents = {nm.split('.')[0]: (p, size) for nm, p, size in msp_entries(orig)}
    for fam, kind in FAMILIES:
        res = relabel_group([orig[ents[b][0]:ents[b][0] + ents[b][1]] for b in fam], [TABS[BUTTONS[b]] for b in fam], RECTS[kind])
        for b, (new, prev) in zip(fam, res):
            p, size = ents[b]; assert len(new) == size
            d[p:p + size] = new; previews[b] = prev
    return bytes(d), previews

# ---------------------------------------------------------------- name entry: Latin letters on the かな page
LATIN_ROWS = ['ＡＢＣＤＥＦＧＨＩＪＫＬＭ', 'ＮＯＰＱＲＳＴＵＶＷＸＹＺ', 'ａｂｃｄｅｆｇｈｉｊｋｌｍ',
              'ｎｏｐｑｒｓｔｕｖｗｘｙｚ', '０１２３４５６７８９－．', '', '']

def dic4(orig):
    """Replace the hiragana page (!!平, 7 rows of 15) with Latin letters; same byte length."""
    i = orig.find('!!平'.encode('cp932')); j = orig.find(b'!!', i + 2)
    old = orig[i:j].decode('cp932')
    rows = old.split('\n'); assert rows[0] == '!!平' and rows[8] == '0105$', rows
    new = '\n'.join(['!!平'] + [r.ljust(15, '\u3000') for r in LATIN_ROWS] + rows[8:])
    nb = new.encode('cp932'); assert len(nb) == j - i, (len(nb), j - i)
    return orig[:i] + nb + orig[j:]

# ---------------------------------------------------------------- marathon mini-game HUD (MARATHON.MSP, BGTST.MSP)
def _draw_fit(text, font, size, maxw):
    """1-bit text, letter spacing tightened (by up to 1 px per gap) to fit maxw. Returns bool array."""
    f = ImageFont.truetype(font, size)
    adv = [f.getlength(c) for c in text]
    tight = 0
    if f.getlength(text) <= maxw:
        l, t, r, b = f.getbbox(text)
        im = Image.new('1', (r + 2, b + 2), 0); d = ImageDraw.Draw(im); d.fontmode = '1'
        d.text((0, 0), text, font=f, fill=1)
        a = np.asarray(im).astype(bool); ys, xs = np.nonzero(a)
        return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    while sum(adv) - tight * (len(text) - 1) > maxw and tight < 1.5: tight += 0.5
    w = int(sum(adv) - tight * (len(text) - 1)) + 2; asc, desc = f.getmetrics()
    im = Image.new('1', (w, asc + desc), 0); d = ImageDraw.Draw(im); d.fontmode = '1'
    x = 0.0
    for c, a in zip(text, adv):
        d.text((round(x), 0), c, font=f, fill=1); x += a - tight
    a = np.asarray(im).astype(bool)
    ys, xs = np.nonzero(a)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]

def _stamp(idx, mask, x0, y0, fg, shadow=None):
    h, w = mask.shape
    if shadow is not None:
        for dy, dx in ((1, 1), (0, 1), (1, 0)):
            sub = idx[y0 + dy:y0 + dy + h, x0 + dx:x0 + dx + w]
            m = mask[:sub.shape[0], :sub.shape[1]]
            sub[m] = shadow
    sub = idx[y0:y0 + h, x0:x0 + w]; sub[mask[:sub.shape[0], :sub.shape[1]]] = fg

HUD_STATS = {'ma_hi004': 'Weight', 'ma_hi005': 'Power', 'ma_hi006': 'Pace', 'ma_hi007': 'Guts',
             'ma_hi008': 'Stamina', 'ma_hi009': 'Health'}

def hud_tim(name, d):
    if name not in HUD_STATS and name not in ('ma_hi039', 'ma_hi042'): return None
    clut, idx, poff, bpp = timpal(d)
    new = idx.copy(); h, w = new.shape
    if name in HUD_STATS:                      # 32x16, text in light colour 1 with dark outline 5
        new[:] = 0
        m = _draw_fit(HUD_STATS[name], SANS_B, 9, w - 3)
        _stamp(new, m, max(1, (w - 1 - m.shape[1]) // 2), (h - 1 - m.shape[0]) // 2, 1, 5)
    elif name == 'ma_hi039':                   # 88x32 bars: エネルギー (rows 0-7) / セイシン (rows 16-23)
        for (r0, r1), word in (((0, 8), 'ENERGY'), ((16, 24), 'SPIRIT')):
            new[r0:r1, 23:64] = 15
            m = _draw_fit(word, SANS_B, 8, 40)[:7]
            _stamp(new, m, 23 + (41 - m.shape[1]) // 2, r0 + (8 - m.shape[0]) // 2, 1, 14)
    elif name == 'ma_hi042':                   # 24x128 vertical: 大会まで後 [days] 日
        new[:] = 0
        for (r0, r1), word in (((8, 86), 'Race in'), ((104, 124), 'days')):
            m = np.rot90(_draw_fit(word, SANS_B, 12 if r0 < 50 else 11, r1 - r0), -1)
            _stamp(new, m, (w - 1 - m.shape[1]) // 2, r0 + (r1 - r0 - m.shape[0]) // 2, 5, 4)
    else:
        return None
    return timpal_pack(d, new, poff, bpp), Image.fromarray(from555(clut[new] & 0x7fff))

def hud_msp(orig):
    d = bytearray(orig); prev = {}
    for nm, p, size in msp_entries(orig):
        r = hud_tim(nm.split('.')[0], orig[p:p + size])
        if r: d[p:p + size] = r[0]; prev[nm.split('.')[0]] = r[1]
    return bytes(d), prev

# ---------------------------------------------------------------- driver
def jobs(img):
    out = []
    t = dpk_get(img, 'IMAGES.DPK', 'TELOP.RGB'); out.append(('IMAGES.DPK', 'TELOP.RGB', *telop(t)))
    t = dpk_get(img, 'IMAGES.DPK', 'NTITLE.RGB'); out.append(('IMAGES.DPK', 'NTITLE.RGB', *ntitle(t)))
    for k in ['00', '01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '12', '13', '14A', '15', '16', '17', '18', '21']:
        nm = 'CRD%s.TIM' % k
        try: t = dpk_get(img, 'IMAGES.DPK', nm)
        except KeyError: continue
        new, prev = cast_card('CRD' + k, t)
        if new: out.append(('IMAGES.DPK', nm, new, prev))
    t = dpk_get(img, 'SHOTPAC.DPK', 'NAME.MSP'); new, prevs = name_msp(t)
    out.append(('SHOTPAC.DPK', 'NAME.MSP', new, prevs))
    for pk in ('MARATHON.MSP', 'BGTST.MSP'):
        t = dpk_get(img, 'SHOTPAC.DPK', pk); new, prevs = hud_msp(t); out.append(('SHOTPAC.DPK', pk, new, prevs))
    t = dpk_get(img, 'SHOTPAC.DPK', 'DIC4.TXT'); out.append(('SHOTPAC.DPK', 'DIC4.TXT', dic4(t), {}))
    return out

def apply(img):
    n = 0
    for dpk, nm, data, _ in jobs(img):
        dpk_put(img, dpk, nm, data); n += 1
    return n

if __name__ == '__main__':
    if sys.argv[1] == '--preview':
        od, img = sys.argv[2], sys.argv[3]; os.makedirs(od, exist_ok=True)
        for dpk, nm, data, prev in jobs(img):
            if isinstance(prev, dict):
                for k, v in prev.items(): v.resize((v.width * 4, v.height * 4), Image.NEAREST).save('%s/%s.png' % (od, k))
            else: prev.save('%s/%s.png' % (od, nm))
    else:
        print('graphics replaced:', apply(sys.argv[1]))
