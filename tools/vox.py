"""Subtitle text inside PN_VOXn.PAC voice clips.

Clip header (one 2 KB sector, big-endian): 'SX9"' ... u32 at 0x28 = offset of the subtitle section.
Subtitle section = entries, one per text page:
    u32 next   (size of this entry incl. padding; 0 = last entry)
    u32 start  (time the page appears)
    u32 length (how long it stays)
    u32 speaker
    text, NUL-terminated, padded to a multiple of 4
Text codes (2 bytes each); bit 0x40 of the high byte is a flag (punctuation/pause), same glyph:
    80 xx        ASCII character xx (proportional font)        e.g. c0 3f = '?'
    81 xx        hiragana, glyph xx-1
    82 xx        katakana, glyph 83+xx-1
    90..9f xx    kanji/symbols, glyph (hi-0x90)*255 + xx + 168"""
import os
import struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def parse(sec):
    if sec[:4] != b'SX9"': raise ValueError('not a voice clip header')
    to = struct.unpack('>I', sec[0x28:0x2c])[0]
    if not 0x30 <= to < 0x7f0: raise ValueError('no subtitle section')
    out, p = [], to
    while p + 16 <= 0x800:
        nxt, start, length, spk = struct.unpack('>IIII', sec[p:p + 16])
        e = p + 16                         # walk the codes: 2 bytes, or 1 for a plain ASCII byte
        while sec[e]: e += 1 if sec[e] < 0x80 else 2
        out.append({'start': start, 'length': length, 'speaker': spk, 'text': sec[p + 16:e]})
        if nxt == 0: break
        p += nxt
    return to, out

def glyph(hi, lo):
    h = hi & ~0x40
    if h == 0x80: return ('a', chr(lo))
    if h == 0x81: return ('g', lo - 1)
    if h == 0x82: return ('g', 83 + lo - 1)
    if 0x90 <= h <= 0x9f: return ('g', (h - 0x90) * 255 + lo + 168)
    return None

def decode(text, table):
    """A byte below 0x80 is a plain one-byte ASCII character (two clips use a half-width space)."""
    s = ''; i = 0
    while i < len(text):
        if text[i] < 0x80: s += chr(text[i]); i += 1; continue
        if i + 1 >= len(text): s += '{%02x}' % text[i]; break
        r = glyph(text[i], text[i + 1])
        s += '{%02x%02x}' % (text[i], text[i + 1]) if r is None else (r[1] if r[0] == 'a' else table.get(r[1], '?'))
        i += 2
    return s

def encode_ascii(t):
    for c in t:
        if not 0x20 <= ord(c) <= 0x7e: raise ValueError('not encodable: %r' % c)
    return b''.join(bytes([0x80, ord(c)]) for c in t)

def build(sec, entries):
    """Rewrite the subtitle section of a clip header. entries: list of (start, length, speaker, text_bytes)."""
    to = struct.unpack('>I', sec[0x28:0x2c])[0]
    body = b''
    for k, (start, length, spk, txt) in enumerate(entries):
        t = txt + b'\0'
        t += b'\0' * ((-len(t)) % 4)
        size = 16 + len(t)
        body += struct.pack('>IIII', 0 if k == len(entries) - 1 else size, start, length, spk) + t
    if to + len(body) > 0x800: raise ValueError('subtitles too long for the clip header (%d bytes)' % (to + len(body)))
    out = bytearray(sec)
    out[to:0x800] = body + b'\0' * (0x800 - to - len(body))
    return bytes(out)

def balanced(words, n, ok):
    """Split words into n chunks of about equal length, each passing ok(); None if that fails."""
    total = sum(len(w) + 1 for w in words); out, cur, acc = [], [], 0
    for i, w in enumerate(words):
        cur.append(w); acc += len(w) + 1
        if len(out) < n - 1 and acc >= total * (len(out) + 1) / n and len(words) - i - 1 >= n - len(out) - 1:
            out.append(' '.join(cur)); cur = []
    if cur: out.append(' '.join(cur))
    return out if len(out) == n and all(ok(x) for x in out) else None

def paginate(english, lines_per_page=3):
    """Split English into pages of at most 3 wrapped lines.
    '||' forces a page break; a single '|' inside a page is kept as a line break.
    Otherwise pages break at sentence ends where possible, and only split a sentence that is itself too long."""
    from wrap import wrap
    import re
    def fit(t):
        if '|' in t: return t.split('|')
        return wrap(t)[1]
    pages = []
    for block in english.split('||'):
        block = block.strip()
        if not block: continue
        if '|' in block:                       # hand-broken page(s): keep the author's lines
            ls = block.split('|')
            pages += ['|'.join(ls[i:i + lines_per_page]) for i in range(0, len(ls), lines_per_page)]
            continue
        sents = []
        for sent in [x for x in re.split(r'(?<=[.!?)])\s+(?=\S)', block) if x]:
            if len(fit(sent)) <= lines_per_page: sents.append(sent); continue
            # a sentence longer than a page: break it at clause boundaries instead of mid-clause
            clauses = [x for x in re.split(r'(?<=[,;:])\s+|(?<=\.\.\.)\s+|(?<=--)\s*', sent) if x]
            while clauses:
                whole = ' '.join(clauses)
                if len(fit(whole)) <= lines_per_page: sents.append(whole); break
                best = None
                for k in range(1, len(clauses)):
                    l, r = ' '.join(clauses[:k]), ' '.join(clauses[k:])
                    nl = len(fit(l))
                    if nl <= lines_per_page:
                        score = (len(fit(r)) > lines_per_page, abs(nl - min(len(fit(r)), lines_per_page)), -nl)
                        if best is None or score < best[0]: best = (score, k)
                if best is None: sents.append(whole); break   # no usable clause break: split by lines
                sents.append(' '.join(clauses[:best[1]])); clauses = clauses[best[1]:]
        cur = ''
        for sent in sents:
            cand = (cur + ' ' + sent).strip()
            if len(fit(cand)) <= lines_per_page:
                cur = cand; continue
            if cur: pages.append('|'.join(fit(cur)))
            ls = fit(sent)
            if len(ls) > lines_per_page:
                # split evenly by length, so the last page isn't a lone word ("you!", "room?")
                bal = balanced(sent.split(' '), -(-len(ls) // lines_per_page), lambda t: len(fit(t)) <= lines_per_page)
                if bal: pages += ['|'.join(fit(x)) for x in bal[:-1]]; ls = fit(bal[-1])
            while len(ls) > lines_per_page:
                pages.append('|'.join(ls[:lines_per_page])); ls = fit(' '.join(ls[lines_per_page:]))
            cur = ' '.join(ls)
        if cur: pages.append('|'.join(fit(cur)))
    return pages

def english_entries(old, english):
    """Paginate English and spread the pages over the clip's original time span."""
    pages = paginate(english)
    t0 = old[0]['start']; t1 = old[-1]['start'] + old[-1]['length']
    span = t1 - t0
    if span < len(pages):
        raise ValueError('clip is too short (%d ticks) for %d subtitle pages' % (span, len(pages)))
    total = sum(len(p) for p in pages) or 1
    floor = min(20, span // len(pages))
    durs = [max(floor, (span * len(p)) // total) for p in pages]
    while sum(durs) > span:                      # trim the longest pages until the pages fit the clip
        i = max(range(len(durs)), key=lambda j: durs[j]); durs[i] -= sum(durs) - span if durs[i] - (sum(durs) - span) >= floor else 1
    durs[-1] += span - sum(durs)
    out, t = [], t0
    for k, p in enumerate(pages):
        out.append((t, durs[k], old[min(k, len(old) - 1)]['speaker'], encode_ascii(p)))
        t += durs[k]
    return out
