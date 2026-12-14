"""Japanese text -> game codes (inverse of textcodec), for #name# variables kept inside English lines."""
import functools
import os
GLYPHS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'glyph_table.tsv')

@functools.lru_cache(None)
def table():
    m = {}
    for l in open(GLYPHS, encoding='utf-8').read().splitlines()[1:]:
        g, ch = l.split('\t')[:2]; g = int(g)
        if ch and ch not in m: m[ch] = g
    return m

def code(g):
    if g < 83: return 0x7f00 | (0xff - g)
    if g < 169: return 0x7e00 | (0xff - (g - 83))
    k = g - 169; return ((0x70 - k // 255) << 8) | (0xff - k % 255)

def encode(text):
    t = table(); out = b''
    for ch in text:
        if ch == '#': out += b'\x80\xdd'; continue
        out += code(t[ch]).to_bytes(2, 'big')
    return out
