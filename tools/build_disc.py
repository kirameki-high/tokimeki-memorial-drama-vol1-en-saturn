"""Build one English disc: original Track 1 .bin + translations/ -> new English Track 1 .bin.

    python tools/build_disc.py ORIGINAL_TRACK1.bin ENGLISH_TRACK1.bin [--tl translations]

`patch.py` in the top folder runs this for every disc it finds. The original is only read.

Steps (see docs/game-internals.md):
  1. Script: every GAMExx.SZ in NAUTS/GAMEn.DPK gets its English lines (translations/script.tsv,
     matched by the Japanese text), rewrapped and repacked; the new DPK goes after the end of the data track.
  2. Name tabs: NAMEIDn.DAT / CHNGIDn.DAT redrawn from translations/names.tsv.
  3. Voiced lines: the subtitles inside PN_VOXn.PAC clips (translations/voice.tsv, matched by the clip's text).
  4. Proofreading minigame: the article pages in DATA.DPK redrawn from translations/articles.py.
  5. Graphics: credits, title subtitle, cast cards, name-entry tabs, marathon HUD (tools/gfx_en.py),
     and the date cards at the start of scenes (tools/datecards.py).
"""
import argparse, collections, os, re, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sz, dpk, iso, reinsert, relocate, nametabs, vox, cdsector, voicemap, wrap
from textcodec import decode_at

ROOT = os.path.dirname(HERE)
JP_TEXT = re.compile(r'[぀-ヿ一-鿿　-〿＀-￯…]')


def glyphs():
    T = {}
    for l in open(os.path.join(HERE, 'glyph_table.tsv'), encoding='utf-8').read().splitlines()[1:]:
        g, ch = l.split('\t')[:2]; T[int(g)] = ch
    return T


def decode(x, T):
    """Game bytes -> text; unknown bytes as {xx}."""
    o, j = '', 0
    while j < len(x):
        r = decode_at(x, j)
        if r is None: o += '{%02x}' % x[j]; j += 1; continue
        o += T[r[1]] if r[0] == 'g' else r[1]; j += r[2]
    return o


def read_file(img, path):
    """A file's bytes from the ISO9660 filesystem of a MODE1/2352 image."""
    lba, size = {p: (l, s) for p, l, s in iso.files(img)}[path]
    with open(img, 'rb') as f:
        return iso.sector(f, lba, (size + 2047) // 2048)[:size]


def disc_number(img):
    names = {p for p, _, _ in iso.files(img)}
    for n in ('1', '2'):
        if 'NAUTS/GAME%s.DPK' % n in names: return n
    raise ValueError('%s is not Track 1 of a NAUTS Drama Series disc' % img)


def rows(path):
    lines = open(path, encoding='utf-8').read().split('\n')
    head = lines[0].split('\t')
    return [dict(zip(head, l.split('\t'))) for l in lines[1:] if l]


def script_lines(files, T):
    """{file: {line index: japanese}} for every text line of every GAMExx.SZ (as in translations/script.tsv)."""
    out = collections.defaultdict(dict)
    for name, data in files:
        if not name.endswith('.SZ'): continue
        _, strings, _ = sz.parse(data)
        for i, x in enumerate(strings):
            if not x: continue
            text = decode(x, T)
            if JP_TEXT.search(text): out[name][i] = text
    return out


# GAME20.SZ is an older copy of GAME1E's double date: its voice refs point into the middle of clips
# (the real clips are referenced by GAME1E), so leave its voice refs alone.
STALE_VOICE = {'GAME20.SZ'}

def build(orig, out, tl=None, log=print):
    tl = tl or os.path.join(ROOT, 'translations')
    assert os.path.abspath(orig) != os.path.abspath(out)
    disc = disc_number(orig)
    T = glyphs()
    _, fonts = dpk.read(read_file(orig, 'NAUTS/FONT.DPK'))
    wrap.load_font(dict(fonts)['KPRFONT.MDB'])

    english = {r['japanese']: r['english'] for r in rows(os.path.join(tl, 'script.tsv')) if r.get('english', '').strip()}
    # voice.tsv rows with id 'd2' are clip texts that only exist on Disc 2
    voice_en = {r['voice_text']: r['english'] for r in rows(os.path.join(tl, 'voice.tsv'))
                if r.get('english', '').strip() and (disc == '2' or r['id'] != 'd2')}
    tabs = {}
    for l in open(os.path.join(tl, 'names.tsv'), encoding='utf-8'):
        if l.startswith('#') or not l.strip(): continue
        r = l.rstrip('\n').split('\t'); tabs[int(r[0])] = r[2:]

    # 1-3: script, name tabs, voice clips
    dpkname = 'NAUTS/GAME%s.DPK' % disc
    header, files = dpk.read(read_file(orig, dpkname))
    where = {f: {i: english[jp] for i, jp in L.items() if jp in english} for f, L in script_lines(files, T).items()}
    out_files, report, voice_jobs = [], [], {}
    for name, data in files:
        if name.endswith('.SZ') and where.get(name):
            E = where[name]
            code, strings, _ = sz.parse(data)
            w2i = {(o + 1) // 2: i for i, o in enumerate(reinsert.offsets(strings)) if strings[i]}
            for cl in voicemap.clips(code) if name not in STALE_VOICE else []:
                fallback = [E.get(w2i.get(w)) for w in cl['lines']]
                # voice.tsv wins (looked up by the clip's own text below); else head + continuation lines
                if not voice_jobs.get(cl['clip']):  # a later scene with full English beats an earlier untranslated ref
                    voice_jobs[cl['clip']] = ' '.join(x for x in fallback if x) if all(fallback) else None
            data, rep = reinsert.rebuild(data, E)
            report.append((name, len(E), rep))
        elif name.endswith('.SZ'):
            code, strings, _ = sz.parse(data)
            for cl in voicemap.clips(code) if name not in STALE_VOICE else []: voice_jobs.setdefault(cl['clip'], None)
        if name.startswith('NAMEID') or name.startswith('CHNGID'):
            col = 0 if name.startswith('NAMEID') else 1
            data = nametabs.build_bytes(data, {t: (v[col] if len(v) > col and v[col] else v[0]) for t, v in tabs.items()})
        out_files.append((name, data))
    log('Disc %s: %d script lines in English' % (disc, sum(len(v) for v in where.values())))
    for name, n, rep in report:
        flag = ''
        if rep.get('over_cap'): flag += '  OVER SIZE CAP by %d bytes' % rep['over_cap']
        if rep['too_long_pinned']: flag += '  %d fixed-position lines too long (left in Japanese)' % len(rep['too_long_pinned'])
        if flag: log('  %-10s %4d lines  %6d -> %6d bytes%s' % (name, n, rep['size'][0], rep['size'][1], flag))
    shutil.copyfile(orig, out)
    relocate.relocate(out, dpkname, dpk.write(header, out_files))

    vbase, vsize = {p: (l, n) for p, l, n in iso.files(out)}['NAUTS/PN_VOX%s.PAC' % disc]
    with open(out, 'rb') as f:
        # clips no scene refers to (save/memory-card messages, phone machines, the album...) get English too
        for v in range((vsize + 2047) // 2048):
            if v not in voice_jobs and iso.sector(f, vbase + v, 1)[:4] == b'SX9"': voice_jobs[v] = None
        secs = {v: iso.sector(f, vbase + v, 1) for v in voice_jobs}
    done, bad = 0, []
    for v, en in sorted(voice_jobs.items()):
        if secs[v][:4] != b'SX9"': continue  # the debug menu (GAME00) points into the middle of some clips
        try:
            _, old = vox.parse(secs[v])
            vt = ' / '.join(vox.decode(e['text'], T) for e in old)
            en = voice_en.get(vt, en)
            if not en: continue
            if not vt.strip() or old[-1]['start'] + old[-1]['length'] <= old[0]['start']:
                continue  # clip shows no subtitle in the original (e.g. a sniffle): leave it as it is
            en = re.sub(r'\{[0-9a-fA-F]{2}\}', '', en)   # script control codes such as {f7} mean nothing in a clip
            new = vox.build(secs[v], vox.english_entries(old, reinsert.ALIASES_APPLY(en)))
            cdsector.patch(out, (vbase + v) * 2048, new); done += 1
        except Exception as e:
            if en: bad.append((hex(v), str(e)))
    log('  voice clips with English subtitles: %d%s' % (done, '  failed: %d %s' % (len(bad), bad[:5]) if bad else ''))

    # Vol. 1 has no proofreading articles
    import gfx1
    log('  graphics/menu files: %d' % gfx1.apply(out, read_file))
    import datecards
    log('  date cards in English: %d' % datecards.apply(out, read_file))

    # player names up to 8 Latin letters (name entry SUBS1/SUBS1S + dialogue DISPLAY, in PROG.DPK)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'names'))
    import apply_names
    apply_names.apply(out)
    log('  longer player names: patched')

    # English text in the opening (MV000001) and ending (MV000002) movies: re-encoded TrueMotion 1 frames
    if disc == '1':
        try:
            import movie_text
            log('  movies with English text: %s' % movie_text.apply(out, read_file(orig, 'NAUTS/MOVIE/MV000001.MOV'),
                                                                      read_file(orig, 'NAUTS/MOVIE/MV000002.MOV'), log))
        except Exception as e:
            log('  movies left in Japanese (%s)' % e)
    return disc


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('orig'); ap.add_argument('out')
    ap.add_argument('--tl', help='translations folder (default: translations/)')
    a = ap.parse_args()
    build(a.orig, a.out, a.tl)
