"""Write the English script as one plain-text file for proofreading.
usage: export_english.py OUT.txt [BETA_LABEL]
Reads translations/script.tsv and voice.tsv the way the builder does (split on tabs, no CSV quoting,
so a line that starts with a quote mark can't swallow the rows after it)."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import build_disc as B
TL = os.path.join(os.path.dirname(HERE), 'translations')
NAMES = [('#虹野さん#', 'Nijino-san'), ('#如月さん#', 'Kisaragi-san'), ('#高見#', '[Surname]'), ('#公人#', '[Given name]')]
def clean(t):
    t = re.sub(r'\s*\|+\s*', ' ', t).strip()
    for a, b in NAMES: t = t.replace(a, b)
    return t
def who(s): return ' / '.join(x for x in s.split(',') if x) if s else ''
def key(r):
    m = re.match(r'\d+/(GAME[0-9A-F]+)\.SZ[#@](\w+)', r['first_seen'])
    return (m.group(1), int(m.group(2), 0)) if m else ('ZZ', 0)
S = B.rows(os.path.join(TL, 'script.tsv')); V = B.rows(os.path.join(TL, 'voice.tsv'))
label = sys.argv[2] if len(sys.argv) > 2 else ''
out = ['Tokimeki Memorial Drama Series Vol. 1: Nijiiro no Seishun - English script %s' % label,
       'Each line: [S id] for script lines, [V id] for voice-only subtitles. Quote the id when you want a line fixed.',
       'Lines are grouped by scene file (GAMExx) in the order they first appear there. Lines that repeat are listed once;',
       'a line said by several characters lists them all (A / B). GAME00 is mostly the developers\' hidden debug menu.',
       'Player names are shown as [Surname] / [Given name]. (voiced) marks spoken lines: the same English is the voice subtitle.',
       '(menu/fixed) lines have a fixed size in the game, so some are abbreviated on purpose.', '']
cur = None
for r in sorted(S, key=lambda r: (key(r), int(r['id']))):
    if key(r)[0] != cur: cur = key(r)[0]; out += ['', '=== %s ===' % cur, '']
    tags = (' (menu/fixed)' if r['kind'] == 'fixed' else '') + (' (voiced)' if r.get('voice_text', '').strip() else '')
    sp = who(r['speaker'])
    out.append('[S%s]%s %s%s' % (r['id'], tags, sp + ': ' if sp else '', clean(r['english']) or '[no English yet]'))
out += ['', '=== Voice-only subtitles, not in any scene script (phone, save messages, album, extra clips) ===', '']
for r in V:
    if r['english'].strip():
        sp = who(r['speaker'])
        out.append('[V%s] %s%s' % (r['id'], sp + ': ' if sp else '', clean(r['english'])))
open(sys.argv[1], 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print(len(out), 'lines')
