"""Check every English line as the game will show it, read back from a built English Track 1.

    python tools/lint_built.py ORIGINAL_TRACK1.bin ENGLISH_TRACK1.bin OUT.tsv

Reads every GAMExx.SZ string and every voice-clip subtitle from both images, keeps the ones that were
Japanese in the original, and reports per line: Japanese left over, unknown codes, lines too wide for
the dialogue box, misspellings (aspell, with the game's names allowed), doubled words, double spaces
and odd punctuation. Writes one row per finding and prints a summary."""
import collections, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import build_disc as B, dpk, sz, iso, vox, wrap

JP = re.compile(r'[぀-ヿ一-鿿　-〿＀-￯]')
VAR = re.compile(r'#[^#\s]{1,8}#')
NAME_WORDS = set('''Kimihito Takami Saki Nijino Mio Kisaragi Shiori Fujisaki Yoshio Saotome Yumi Minori Akiyama
Ayako Katagiri Yuina Himuro Mira Kagami Megumi Mikihara Nozomi Kiyokawa Yuko Asahina Yukari Koshiki Rei Ijuin
Sawatari Kirameki Hibikino Tokimeki chan kun san senpai sensei Tachibana Yoko Hokkaido Shinkansen Nijiiro
Seishun ramen onigiri bento yakisoba takoyaki okonomiyaki Kyoto Tokyo yen Ichiban'''.split())


def box_lines(text):
    """'|'-separated lines -> (index in page, line)."""
    return [(i % 3, l) for i, l in enumerate(text.split('|'))]


def too_wide(text):
    out = []
    for k, l in box_lines(VAR.sub('\x01', text)):
        lim = wrap.FIRST if k == 0 else wrap.OTHER
        try:
            w = wrap.px(l)
        except KeyError:
            continue
        if w > lim: out.append('%d px > %d: %s' % (w, lim, l))
    return out


def style(text):
    t = re.sub(r' *\|+ *', ' ', text).strip()
    out = []
    if re.search(r'\b(\w+) \1\b', t, re.I) and not re.search(r'\b(\w+)[,.!?]* \1\b.*', 'x'):
        m = re.search(r'\b(\w+) \1\b', t, re.I)
        if m.group(1).lower() not in ('ha', 'heh', 'hey', 'no', 'yes', 'come', 'very', 'go', 'that', 'had', 'so', 'now', 'there', 'okay', 'wait', 'hm', 'huh', 'well', 'oh', 'ah', 'ow', 'bye', 'run', 'more', 'far', 'over', 'again', 'faster', 'quick', 'hurry', 'here', 'out', 'right', 'sorry', 'thank', 'please', 'one', 'big', 'step', 'fight', 'hip', 'win', 'tsk', 'mm', 'uh', 'um', 'er', 'eh', 'huff', 'puff'):
            out.append('doubled word: ' + m.group(0))
    if '  ' in t.strip(): out.append('double space')
    if re.search(r' [,!?;:]| \.(?!\.)', t): out.append('space before punctuation')
    if re.search(r'[a-z][.!?][A-Z]', t) and not re.search(r'[A-Z]\.[A-Z]', t): out.append('no space after sentence')
    return out


def strings_of(img):
    _, fs = dpk.read(B.read_file(img, 'NAUTS/GAME1.DPK'))
    return {n: sz.parse(d)[1] for n, d in fs if n.endswith('.SZ')}


def voices_of(img, T):
    base, size = {p: (l, n) for p, l, n in iso.files(img)}['NAUTS/PN_VOX1.PAC']
    out = {}
    with open(img, 'rb') as f:
        f.seek(base * 2352)
        raw = f.read(((size + 2047) // 2048) * 2352)
    for k in range(len(raw) // 2352):
        sec = raw[k * 2352 + 16:k * 2352 + 16 + 2048]
        if sec[:4] != b'SX9"': continue
        try:
            _, es = vox.parse(sec)
        except Exception:
            continue
        out[k] = [vox.decode(e['text'], T) for e in es]
    return out


def main(orig, en, out_path):
    T = B.glyphs()
    wrap.load_font(dict(dpk.read(B.read_file(orig, 'NAUTS/FONT.DPK'))[1])['KPRFONT.MDB'])
    rows = []          # (where, japanese, english, kind, problem)
    se = strings_of(en)
    seen_en = []
    n_lines = 0
    for name in sorted(se):
        for i, x in enumerate(se[name]):
            if not x: continue
            e = B.decode(x, T)
            if not re.search('[A-Za-z]', e): continue
            n_lines += 1
            seen_en.append(('%s#%d' % (name, i), '', e, 'script'))
    vo, ve = voices_of(orig, T), voices_of(en, T)
    n_voice = 0
    for c in sorted(vo):
        jp = ' / '.join(vo[c])
        if not JP.search(jp): continue
        n_voice += 1
        e = '||'.join(ve.get(c, []))
        seen_en.append(('clip 0x%x' % c, jp, e, 'voice'))
    words = collections.defaultdict(list)
    for where, jp, e, kind in seen_en:
        plain = VAR.sub('', e)
        if JP.search(plain): rows.append((where, jp, e, kind, 'Japanese left in the English'))
        if re.search(r'\{[0-9a-f]{2,4}\}', plain) and kind == 'voice' or '{' in plain and kind == 'voice': rows.append((where, jp, e, kind, 'unknown code'))
        for p in too_wide(re.sub(r'\{[0-9a-f]{2}\}', '', e)) if kind == 'script' else []:
            rows.append((where, jp, e, kind, 'too wide: ' + p))
        if kind == 'voice':
            for pg in e.split('||'):
                if len(pg.split('|')) > 3: rows.append((where, jp, e, kind, 'more than 3 lines on a page'))
                for l in pg.split('|'):
                    try:
                        if wrap.px(l) > wrap.OTHER: rows.append((where, jp, e, kind, 'too wide: %d px: %s' % (wrap.px(l), l)))
                    except KeyError: pass
        for p in style(re.sub(r'\{[0-9a-f]{2}\}', '', plain)):
            rows.append((where, jp, e, kind, p))
        for w in re.findall(r"[A-Za-z][A-Za-z']*", plain.replace('|', ' ')):
            words[w.strip("'")].append((where, jp, e, kind))
    ws = [w for w in words if w and w not in NAME_WORDS]
    bad = subprocess.run(['aspell', 'list', '--lang=en', '--ignore-case'], input='\n'.join(ws), capture_output=True,
                         text=True).stdout.split()
    for w in sorted(set(bad)):
        for where, jp, e, kind in words[w]:
            rows.append((where, jp, e, kind, 'spelling: ' + w))
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('where\tkind\tproblem\tenglish\tjapanese\n')
        for where, jp, e, kind, p in rows:
            f.write('\t'.join([where, kind, p, e, jp]) + '\n')
    print('script lines checked:', n_lines, ' voice clips checked:', n_voice)
    c = collections.Counter(re.sub(r':.*', '', r[4]) for r in rows)
    for k, v in c.most_common(): print('%6d  %s' % (v, k))


if __name__ == '__main__':
    main(*sys.argv[1:4])
