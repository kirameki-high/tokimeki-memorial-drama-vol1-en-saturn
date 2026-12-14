"""Extract the Japanese script from your discs into fresh, empty translation sheets.

    python tools/extract_script.py "Disc 1 (Track 1).bin" "Disc 2 (Track 1).bin" [-o work]

Writes, in the output folder (default work/, which git ignores):
  script_lines.tsv  every text line of every script file on both discs (disc, file, index, kind, speaker, ...)
  script.tsv        one row per unique Japanese line, english column empty  (same layout as translations/script.tsv)
  voice.tsv         one row per unique voice-clip subtitle, english column empty (same layout as translations/voice.tsv)
Use it to start a translation from scratch, or to look up where a line is used.
The script is identical on both discs; Disc 2 only adds voice clips."""
import sys, re, collections, os, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sz, reinsert, voicemap, vox, iso, dpk, build_disc
ap = argparse.ArgumentParser(); ap.add_argument('bins', nargs='+'); ap.add_argument('-o', default='work')
A = ap.parse_args(); os.makedirs(A.o, exist_ok=True)
IMG = {build_disc.disc_number(b): b for b in A.bins}
VOX = {}
BADCLIP = []
CLIPS = []
def clip_text(disc, v):
    if disc not in VOX:
        if disc not in IMG: VOX[disc] = None
        else:
            fh = open(IMG[disc], 'rb'); lba = {p: l for p, l, _ in iso.files(IMG[disc])}['NAUTS/PN_VOX%s.PAC' % disc]; VOX[disc] = (fh, lba)
    if VOX[disc] is None: return ''
    fh, lba = VOX[disc]
    try: _, E = vox.parse(iso.sector(fh, lba + v, 1))
    except Exception as e: BADCLIP.append((disc, hex(v), str(e))); return '?'
    return ' / '.join(vox.decode(e['text'], T) for e in E)
from textcodec import decode_at
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = build_disc.glyphs()
TABS = {1001: 'Saki', 1002: 'You'}
for l in open(os.path.join(ROOT, 'translations', 'names.tsv'), encoding='utf-8'):
    if l.startswith('#') or not l.strip(): continue
    r = l.rstrip('\n').split('\t'); TABS[int(r[0]) + 1] = r[2]

def dec(x):
    o, j = '', 0
    while j < len(x):
        r = decode_at(x, j)
        if r is None: o += '{%02x}' % x[j]; j += 1; continue
        o += T[r[1]] if r[0] == 'g' else r[1]; j += r[2]
    return o

def japanese(x):
    return bool(x)   # leading half-width chars (e.g. "10年") are fine; non-text is filtered by the kana/kanji check below

lines = []
for disc in sorted(IMG):
    for f, d in dpk.read(build_disc.read_file(IMG[disc], 'NAUTS/GAME%s.DPK' % disc))[1]:
        if not f.endswith('.SZ'): continue
        code, strings, trailer = sz.parse(d)
        offs = reinsert.offsets(strings)
        spk = collections.defaultdict(set)
        for m in re.finditer(rb'\xc0[\x6a\x6b\x6e]\xe3(..)(..)', code, re.S):
            spk[int.from_bytes(m.group(2), 'big')].add(int.from_bytes(m.group(1), 'big'))
        for m in re.finditer(rb'\xc0\x01\xa0(.)(..)', code, re.S):   # Vol. 1 date-scene text op
            spk[int.from_bytes(m.group(2), 'big')].add(1000 + m.group(1)[0])
        voice = {}                      # line index -> ('head', clip, [continuation idx]) or ('cont', head idx)
        w2i = {(o + 1) // 2: k for k, o in enumerate(offs) if strings[k]}
        for cl in voicemap.clips(code):
            idx = [w2i.get(w) for w in cl['lines']]
            if idx[0] is None: continue
            if idx[0] in voice and voice[idx[0]][0] != 'head': del voice[idx[0]]   # Vol. 1: a line can head one clip and continue another
            voice.setdefault(idx[0], ('head', [], idx[1:]))[1].append(cl['clip'])
            for k in idx[1:]:
                if k is not None and voice.get(k, ('cont',))[0] != 'head': voice[k] = ('cont', idx[0])
        for i, x in enumerate(strings):
            if not japanese(x): continue
            w = (offs[i] + 1) // 2
            kind = 'dialogue' if w in spk else 'fixed'
            who = ','.join(TABS.get(s, 'speaker %d' % s) for s in sorted(spk.get(w, ())))
            text = dec(x)
            if not re.search(r'[\u3040-\u30ff\u4e00-\u9fff\u3000-\u303f\uff00-\uffef…]', text): continue  # voice ids, labels
            vt, vnote = '', ''
            if i in voice and voice[i][0] == 'head':
                vt = ' + '.join(clip_text(disc, v) for v in voice[i][1])
                for v in voice[i][1]:
                    CLIPS.append((disc, f, v, who, clip_text(disc, v), text,
                                  [dec(strings[k]) for k in voice[i][2] if k is not None]))
                if voice[i][2]: vnote = 'clip also speaks the next %d line(s)' % len(voice[i][2])
            elif i in voice:
                vnote = 'spoken inside the clip of: ' + dec(strings[voice[i][1]])
            lines.append((disc, f, i, kind, who, len(x), text, vt, vnote))

with open(os.path.join(A.o, 'script_lines.tsv'), 'w', encoding='utf-8') as o:
    o.write('disc\tfile\tindex\tkind\tspeaker\tbytes\tjapanese\tvoice_text\tvoice_note\n')
    for r in lines: o.write('\t'.join(map(str, r)) + '\n')

uniq = collections.OrderedDict()
for disc, f, i, kind, who, nb, jp, vt, vnote in lines:
    u = uniq.setdefault(jp, {'n': 0, 'kind': set(), 'who': set(), 'min': nb, 'first': '%s/%s#%d' % (disc, f, i), 'vt': '', 'vnote': ''})
    u['vt'] = u['vt'] or vt; u['vnote'] = u['vnote'] or vnote
    u['n'] += 1; u['kind'].add(kind); u['min'] = min(u['min'], nb)
    if who: u['who'].update(who.split(','))
out = os.path.join(A.o, 'script.tsv')
with open(out, 'w', encoding='utf-8') as o:
    o.write('id\tjapanese\tenglish\tspeaker\tkind\tmax_bytes\toccurrences\tfirst_seen\tvoice_text\tvoice_note\n')
    for k, (jp, u) in enumerate(uniq.items(), 1):
        kind = 'fixed' if 'fixed' in u['kind'] else 'dialogue'
        mx = str(u['min']) if kind == 'fixed' else ''
        o.write('%d\t%s\t\t%s\t%s\t%s\t%d\t%s\t%s\t%s\n' % (k, jp, ','.join(sorted(u['who'])), kind, mx, u['n'], u['first'], u['vt'], u['vnote']))
print(len(lines), 'lines,', len(uniq), 'unique; unreadable clips:', len(BADCLIP), BADCLIP[:5])

# voice_sheet.tsv: one row per unique voice-clip subtitle text (what voiced lines actually show)
vs = collections.OrderedDict()
for disc, f, v, who, vt, head, conts in CLIPS:
    if not vt or vt == '?': continue
    u = vs.setdefault(vt, {'n': 0, 'who': set(), 'script': ' '.join([head] + conts), 'first': '%s/%s@%s' % (disc, f, hex(v))})
    u['n'] += 1
    if who: u['who'].update(who.split(','))
out = os.path.join(A.o, 'voice.tsv')
with open(out, 'w', encoding='utf-8') as o:
    o.write('id\tvoice_text\tenglish\tspeaker\tclips\tscript_text\tfirst_seen\n')
    for k, (vt, u) in enumerate(vs.items(), 1):
        o.write('%d\t%s\t\t%s\t%d\t%s\t%s\n' % (k, vt, ','.join(sorted(u['who'])), u['n'], u['script'], u['first']))
print(len(vs), 'unique voice subtitles')
