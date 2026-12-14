"""Rebuild a GAMExx.SZ with English lines.

How the game finds a line: text commands in the bytecode carry the line's position
in 2-byte steps, W = (table_offset + 1) // 2, where table_offset counts from the start
of the string table (4 + H). Known text commands:  c0 6a|6b|6e  e3 <u16 speaker/arg>  <u16 W>
Strings only reached through other commands (choices, letters, file names) stay pinned at
their original position; English for those is written in place if it fits.

Movable lines are freed and the English is packed first-fit into free space (odd offsets,
so 2W lands exactly on the first byte), or appended at the end of the table."""
import os
import re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sz
from wrap import wrap, px

MAX_SZ = 101900   # largest GAMExx.SZ proven to load (note 08)
TEXT_OP = re.compile(rb'\xc0[\x6a\x6b\x6e]\xe3..(..)', re.S)
DATE_OP = re.compile(rb'\xc0\x01\xa0.(..)', re.S)   # Vol. 1 date scenes (GAME00/07): c0 01 a0 <speaker> <u16 W>; always lands on a line start
ALIASES = {'{SURNAME}': '#高見#', '{NAME}': '#公人#'}
def ALIASES_APPLY(text):
    """Voice subtitles are plain ASCII; name variables are not supported there yet (reported, not dropped)."""
    for k, v in ALIASES.items(): text = text.replace(k, v)
    # nickname variables in voiced lines: the audio says the default name, so the subtitle does too
    for k, v in VOICE_LITERAL.items(): text = text.replace(k, v)
    if VAR.search(text): raise ValueError('name variable in a voiced line')
    return text

VOICE_LITERAL = {'#虹野さん#': 'Nijino-san', '#如月さん#': 'Kisaragi-san'}
VAR = re.compile(r'#[^#\s]{1,8}#')

def encode_en(text, do_wrap=True):
    """English -> game bytes. #...# name variables (e.g. #高見#, #公人#, #館林さん#) and the aliases
    {SURNAME} / {NAME} are kept as the game's variable codes; everything else must be printable ASCII.
    Lines are wrapped with '|' unless they already contain one."""
    import jpenc
    for k, v in ALIASES.items(): text = text.replace(k, v)
    # Nickname slots (what the hero calls Saki / Mio) hold Japanese text in the game, so the English
    # script spells out the default nickname instead (the in-game nickname choice no longer changes it).
    for k, v in VOICE_LITERAL.items(): text = text.replace(k, v)
    vars_ = VAR.findall(text)
    t = VAR.sub('\x01', text)
    t = re.sub(r'\{([0-9a-fA-F]{2})\}', lambda m: chr(0xe000 + int(m.group(1), 16)), t)   # raw control bytes, e.g. {f7}
    if do_wrap:
        # same page logic as voice subtitles: 3 lines a page, breaks at sentence/clause ends;
        # a short page is padded with empty lines so the next page starts where we want it
        import vox
        pages = [p.split('|') for p in vox.paginate(t)]
        t = '|'.join('|'.join(p + [''] * (3 - len(p))) if k < len(pages) - 1 else '|'.join(p)
                     for k, p in enumerate(pages))
    out, k = b'', 0
    for ch in t:
        if ch == '\x01': out += jpenc.encode(vars_[k]); k += 1
        elif ch >= '\ue000': out += bytes([ord(ch) - 0xe000])
        else: out += sz.enc_ascii(ch)
    return out

def offsets(strings):
    offs, o = [], 0
    for x in strings: offs.append(o); o += len(x) + 1
    return offs

def rebuild(data, english):
    """english: {string_index: english_text}. Returns (new file bytes, report dict)."""
    code, strings, trailer = sz.parse(data)
    table = bytearray(data[4 + len(code):4 + len(code) + struct.unpack('>H', data[2:4])[0]])
    offs = offsets(strings)
    w2i = {(o + 1) // 2: i for i, o in enumerate(offs) if strings[i]}
    fields = {}                     # string index -> list of code positions of its W field
    for m in TEXT_OP.finditer(code):
        w = int.from_bytes(m.group(1), 'big')
        if w in w2i: fields.setdefault(w2i[w], []).append(m.start(1))
    for m in DATE_OP.finditer(code):
        w = int.from_bytes(m.group(1), 'big')
        if w in w2i: fields.setdefault(w2i[w], []).append(m.start(1))
    # other commands that take a line position: c0 00 W (letters), c0 51 W (file names), c0 71 W W.. (choices)
    other = set(int.from_bytes(m.group(1), 'big') for m in re.finditer(rb'\xc0[\x00\x51](..)', code, re.S))
    for m in re.finditer(rb'\xc0\x71((?:..){2,6})', code, re.S):
        g = m.group(1); other.update(int.from_bytes(g[k:k + 2], 'big') for k in range(0, len(g), 2))
    pinned = {i for i, o in enumerate(offs) if not strings[i] or i not in fields or (o + 1) // 2 in other}
    rep = {'moved': 0, 'in_place': 0, 'too_long_pinned': [], 'pinned_total': len(pinned)}
    enc = {i: encode_en(t) for i, t in english.items()}
    # free the movable lines that have English
    free = []                       # (start, end) byte ranges in table that may be reused
    for i in sorted(enc):
        if i in pinned:
            if len(enc[i]) <= len(strings[i]):
                o = offs[i]; table[o:o + len(strings[i])] = enc[i] + b'\0' * (len(strings[i]) - len(enc[i]))
                rep['in_place'] += 1
            else:
                rep['too_long_pinned'].append(i)
            continue
        o = offs[i]; table[o:o + len(strings[i]) + 1] = b'\0' * (len(strings[i]) + 1)
        free.append([o, o + len(strings[i]) + 1])
    # merge adjacent free ranges
    free.sort(); merged = []
    for a, b in free:
        if merged and a <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], b)
        else: merged.append([a, b])
    # keep one NUL before each range so the previous string stays terminated
    for r in merged:
        if r[0] > 0: r[0] += 0 if table[r[0] - 1] == 0 else 1
    code = bytearray(code)
    placed_at = {}
    for i in sorted(enc, key=lambda i: -len(enc[i])):
        if i in pinned: continue
        if enc[i] in placed_at:
            for p in fields[i]: code[p:p + 2] = placed_at[enc[i]].to_bytes(2, 'big')
            rep['moved'] += 1; rep['shared'] = rep.get('shared', 0) + 1
            continue
        need = len(enc[i]) + 1
        placed = None
        for r in merged:
            a = r[0] if r[0] % 2 == 1 else r[0] + 1
            if a + need <= r[1]:
                placed = a; r[0] = a + need; break
        if placed is None:
            if len(table) % 2 == 0: table += b'\0'
            placed = len(table); table += b'\0' * need
        table[placed:placed + len(enc[i])] = enc[i]
        w = (placed + 1) // 2
        assert 2 * w - 1 == placed
        for p in fields[i]: code[p:p + 2] = w.to_bytes(2, 'big')
        placed_at[enc[i]] = w
        rep['moved'] += 1
    while len(table) > 1 and table[-1] == 0 and table[-2] == 0 and len(table) > len(data) - 8 - len(code):
        table = table[:-1]
    if not table.endswith(b'\0'): table += b'\0'
    if len(table) > 0xFFFF:
        # the 16-bit size field wraps; put a copy of the trailer where the wrapped size points, if that spot is free
        p = len(table) & 0xFFFF
        if any(table[p - 1:p + 5]):
            raise ValueError('string table %d bytes > 64 KB and the wrapped trailer spot is in use' % len(table))
        table[p:p + 4] = trailer
        rep['trailer_copy'] = p
    out = struct.pack('>HH', len(code), len(table) & 0xFFFF) + bytes(code) + bytes(table) + trailer
    rep['size'] = (len(data), len(out)); rep['table'] = len(table)
    if len(out) > MAX_SZ: rep['over_cap'] = len(out) - MAX_SZ
    return out, rep
