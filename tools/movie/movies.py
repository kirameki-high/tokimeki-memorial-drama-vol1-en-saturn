"""Replace the Japanese on-screen text in MV000001.MOV (opening) and MV000002.MOV (ending) with English.
usage: movies.py SRC_DIR OUT_DIR [--preview]
Text removal: the Japanese text pixels (found per card) are inpainted from their surroundings in each frame; the English is
drawn with the same per-frame fade (alpha measured from the original). Frames are re-encoded with tm1.c from the first
changed frame up to the next original keyframe after the last changed one, so the rest of each movie stays bit-identical."""
import sys, os, struct, ctypes, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tm, avi
from cardlib import c3, pack, dil, inpaint, plates
from PIL import Image, ImageDraw, ImageFont
FD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'fonts') + os.sep   # tools/fonts
SANS_M, SANS_B = FD + 'Inter-Medium.otf', FD + 'Inter-SemiBold.otf'
ITAL = FD + 'Z003-MediumItalic.otf'
SERIF = FD + 'P052-Roman.otf'

def credit(name, mov, window, steady, boxes, blocks, thr=23):
    return dict(name=name, mov=mov, window=window, steady=steady, boxes=boxes, blocks=blocks, thr=thr, color='white', shadow=0.2)
# blocks: (centre x, [(text, font, px, centre y), ...])
def two(cx, role, actor, y1=101, y2=121):
    return (cx, [(role, SANS_M, 11, y1), (actor, SANS_B, 15, y2)])
CARDS = [
 dict(name='spring', mov=1, window=(8, 186), steady=None, maskframe=60, grow=3, shadow=0.25, plate=(190, 98), boxes=[(58, 212, 48, 90)], color='white',
      blocks=[(None, [('Spring 1997', ITAL, 30, None)])]),
 credit('saki', 1, (150, 268), (175, 240), [(195, 281, 93, 132)], [two(238, 'Saki Nijino', 'Sachiko Sugawara')]),
 credit('minori', 1, (318, 436), (345, 410), [(8, 96, 93, 130)], [two(51, 'Minori Akiho', 'Sakura Tange')]),
 credit('yoshio', 1, (486, 606), (510, 585), [(195, 281, 93, 132)], [two(238, 'Yoshio Saotome', 'Yuji Ueda')]),
 credit('mio_shiori', 1, (652, 770), (675, 740), [(8, 96, 93, 131), (195, 281, 93, 131)],
        [two(51, 'Mio Kisaragi', 'Akiko Sekine'), two(238, 'Shiori Fujisaki', 'Mami Kingetsu')]),
 credit('yuina_rei', 1, (818, 945), (835, 925), [(8, 96, 92, 129), (163, 284, 92, 129)],
        [two(51, 'Yuina Himoo', 'Tomoko Naka'), two(223, 'Rei Ijuin', 'Narumi Tsunoda')]),
 credit('yumi_mira', 1, (990, 1112), (1000, 1090), [(6, 106, 93, 129), (176, 284, 93, 129)],
        [two(56, 'Yumi Saotome', 'Kurin Yoshiki'), two(230, 'Mira Kagami', 'Rei Igarashi')]),
 credit('mie', 1, (1150, 1280), (1180, 1245), [(101, 187, 94, 143)],
        [(144, [('Mie Kuribayashi', SANS_M, 11, 101), ('Mie Kuribayashi', SANS_B, 15, 120), ('(special guest)', SANS_M, 9, 136)])]),
 credit('song', 1, (1310, 1440), (1330, 1395), [(173, 284, 88, 138)],
        [(229, [('Theme Song', SANS_M, 10, 95), ('"So Glad I Met You"', SANS_B, 12, 111), ('Saki Nijino', SANS_B, 14, 128)])], thr=20),
 dict(name='title', mov=1, window=(1900, 2177), steady=(1990, 2100), boxes=[(12, 278, 42, 102)], color='black', thr=None, grow=2,
      blocks=[(None, [('Nijiiro no Seishun', SERIF, 30, None)])]),
 dict(name='end', mov=2, window=(320, 405), steady=(370, 405), boxes=[(20, 74, 76, 130)], color='white', thr=22, shadow=0.2, grow=2,
      blocks=[(None, [('The End', ITAL, 24, None)])]),
]

def render(blocks, bbox_all):
    S = 4; im = Image.new('L', (288 * S, 144 * S), 0); dr = ImageDraw.Draw(im)
    for cx, lines in blocks:
        for text, font, px, cy in lines:
            f = ImageFont.truetype(font, px * S)
            bb = dr.textbbox((0, 0), text, font=f); w, h = bb[2] - bb[0], bb[3] - bb[1]
            x_c = cx if cx is not None else (bbox_all[0] + bbox_all[1]) / 2
            y_c = cy if cy is not None else (bbox_all[2] + bbox_all[3]) / 2
            x_c = min(max(x_c, w / S / 2 + 4), 284 - w / S / 2)
            dr.text((x_c * S - w / 2 - bb[0], y_c * S - h / 2 - bb[1]), text, font=f, fill=255)
    return np.asarray(im.resize((288, 144), Image.BOX), float) / 255

def card_mask(c, F):
    m = np.zeros((144, 288), bool); boxm = np.zeros((144, 288), bool)
    for x0, x1, y0, y1 in c['boxes']: boxm[y0:y1, x0:x1] = True
    if c.get('maskframe') is not None:
        soft = np.clip((c3(F[c['maskframe']]).mean(-1) - 1) / 29, 0, 1) * boxm
        return soft > 0.04, soft
    S = np.array([c3(F[i]) for i in range(c['steady'][0], c['steady'][1], 2)])
    if c['color'] == 'white':
        core = (S.min(-1).min(0) >= c['thr']) & ((S.max(-1) - S.min(-1)).max(0) <= 5) & (S.mean(-1).std(0) <= 1.2)
    else:
        core = S.max(-1).max(0) <= 14
    core &= boxm
    return core, core.astype(float)

def process(src, cards, preview=None):
    d, v = tm.frames(src)
    n = len(v)
    fr = np.zeros((144, 288), np.uint16); orig = []; kinds = []
    for i in range(n):
        c = d[v[i][2] + 8:v[i][2] + 8 + v[i][3]]
        k = tm.decode(c, fr)[0] if c else 'empty'
        orig.append(fr & 0x7fff); kinds.append(k)
    targets = {}
    for c in cards:
        core, soft = card_mask(c, orig)
        hole = dil(core, c.get('grow', 1))
        E = render(c['blocks'], (min(b[0] for b in c['boxes']), max(b[1] for b in c['boxes']),
                                 min(b[2] for b in c['boxes']), max(b[3] for b in c['boxes'])))
        Esh = dil(E > 0.25, 1).astype(float) if c.get('shadow') else None
        T = 30.0 if c['color'] == 'white' else float(np.median(c3(orig[(c['steady'] or (60, 61))[0]])[core].mean(-1)))
        alphas = {}; bgs = {}
        pl = {}
        if c.get('plate'):
            excl = np.zeros((144, 288), bool); excl[88:144, 140:288] = True   # the next credit
            pl = plates({i: c3(orig[i]) for i in range(c['plate'][1], c['plate'][0] + 1)}, c['plate'][0], c['plate'][1], hole, excl)
        for i in range(c['window'][0], c['window'][1] + 1):
            f = c3(targets.get(i, orig[i]))
            bg = np.where(hole[..., None], pl[i], f) if i in pl else inpaint(f, hole)
            w = soft[..., None] * (T - bg)
            num = ((f - bg) * w).sum(); den = (w * (T - bg) * soft[..., None]).sum()
            alphas[i] = float(np.clip(num / den, 0, 1)) if den > 1e-6 else 0.0
            bgs[i] = (f, bg)
        ks = sorted(alphas); a_arr = np.array([alphas[k] for k in ks])
        sm = np.array([np.median(a_arr[max(0, j - 2):j + 3]) for j in range(len(a_arr))])
        top = np.percentile(sm, 90)
        if top > 0.5: sm = np.clip(sm / top, 0, 1)
        for j, i in enumerate(ks):
            a = sm[j]; f, bg = bgs[i]
            clean = bg
            if a < 0.04:
                continue
            ae = (a * E)[..., None]
            if c.get('shadow'):
                O = np.clip(Esh - E, 0, 1)[..., None] * a * c['shadow']
                clean = clean * (1 - O)
            new = clean * (1 - ae) + T * ae
            reg = (hole | (E > 0.01) | (dil(E > 0.25, 1)))[..., None]
            targets[i] = pack(np.where(reg, new, f))
        print(c['name'], 'alpha', ' '.join('%d:%.2f' % (k, sm[j]) for j, k in enumerate(ks) if j % 10 == 0), flush=True)
    if preview:
        return orig, targets
    # encode
    out = ctypes.create_string_buffer(400000); newchunks = {}; rec = None; dirty = False; nenc = 0
    for i in range(n):
        c = d[v[i][2] + 8:v[i][2] + 8 + v[i][3]]
        tgt = targets.get(i)
        changed = tgt is not None and not np.array_equal(tgt, orig[i])
        if kinds[i] in ('empty', 'nop'):
            pass  # a NOP frame repeats the previous picture; any small change on it is dropped
            if dirty and changed is False and kinds[i] == 'nop':
                pass
            continue
        if not changed and (not dirty or kinds[i] == 'key'):
            rec = None; dirty = False; continue
        if rec is None:
            rec = orig[i - 1].copy() if i else np.zeros((144, 288), np.uint16)
            # decoder state is the original decoded frame i-1 (with garbage bits): rebuild it exactly
            fr2 = np.zeros((144, 288), np.uint16)
            for j in range(i):
                cj = d[v[j][2] + 8:v[j][2] + 8 + v[j][3]]
                if cj: tm.decode(cj, fr2)
            rec = fr2
        if tgt is None: tgt = orig[i]
        hs, hb = tm.hdr(c)
        key = kinds[i] == 'key'
        if key:
            skip = np.zeros(72 * 36, np.uint8); prev = np.zeros_like(rec)
        else:
            diff = np.abs(c3(rec & 0x7fff) - c3(tgt)).reshape(36, 4, 72, 4, 3).max(axis=(1, 3, 4))
            skip = (diff <= 2).astype(np.uint8).ravel(); prev = rec.copy()
        work = prev.copy()
        nb = tm.L.tm1_encode(np.ascontiguousarray(tgt).ctypes.data, work.ctypes.data, skip.ctypes.data, int(key), 20.0, out, 400000)
        assert nb > 0, (i, nb)
        data = out.raw[:nb]
        chk = prev.copy(); m = tm.L.tm1_decode(out, nb, int(key), chk.ctypes.data)
        assert m >= 0 and np.array_equal(chk, work), i
        rec = work; dirty = True; nenc += 1
        hb = list(hb); hb[0] = 8
        newchunks[i] = tm.scramble(c[0], hb, data[0]) + data
    print('re-encoded frames:', nenc, flush=True)
    return rebuild(d, v, newchunks)

def rebuild(d, v, newchunks):
    vid_pos = {c[2]: i for i, c in enumerate(v)}
    def rb(p, end):
        o = bytearray()
        while p + 8 <= end:
            tag = d[p:p + 4]; ln = struct.unpack('<I', d[p + 4:p + 8])[0]
            if tag in (b'RIFF', b'LIST'): body = d[p + 8:p + 12] + rb(p + 12, p + 8 + ln)
            elif tag == b'00dc' and vid_pos.get(p) in newchunks: body = newchunks[vid_pos[p]]
            else: body = d[p + 8:p + 8 + ln]
            o += tag + struct.pack('<I', len(body)) + body + (b'\0' if len(body) & 1 else b'')
            p += 8 + ln + (ln & 1)
        return bytes(o)
    nd = bytearray(rb(0, len(d)))
    och = avi.chunks(d); nch = avi.chunks(bytes(nd))
    oidx = [c for c in och if c[1] == b'idx1'][0]
    oents = [struct.unpack('<4sIII', d[oidx[2] + 8 + 16 * k:][:16]) for k in range(oidx[3] // 16)]
    movi = [c for c in nch if c[1] == b'LISTmovi'][0][2] + 8
    idx = [c for c in nch if c[1] == b'idx1'][0]
    ents = [c for c in nch if c[0] >= 2 and movi < c[2] < idx[2]]
    def nm(e): return e[1][4:8] if e[1][:4] == b'LIST' else e[1]
    j = 0; p = idx[2] + 8
    for k, o in enumerate(oents):
        while nm(ents[j]) != o[0]: j += 1
        e = ents[j]; j += 1
        nd[p + 16 * k:p + 16 * k + 16] = struct.pack('<4sIII', o[0], o[1], e[2] - movi, e[3])
    return bytes(nd)

if __name__ == '__main__':
    src_dir, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    only = sys.argv[3].split(',') if len(sys.argv) > 3 else None
    for mov, fn in ((1, 'MV000001.MOV'), (2, 'MV000002.MOV')):
        cs = [c for c in CARDS if c['mov'] == mov and (not only or c['name'] in only)]
        if not cs: continue
        data = process(os.path.join(src_dir, fn), cs)
        open(os.path.join(out_dir, fn), 'wb').write(data)
        print(fn, len(data), 'orig', os.path.getsize(os.path.join(src_dir, fn)), flush=True)
