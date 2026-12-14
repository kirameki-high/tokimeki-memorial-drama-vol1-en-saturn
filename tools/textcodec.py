"""Decode one 16-bit text code from GAMExx.SZ. Returns (kind, value) or None.
kind 'g' = glyph index into KPRFONT (value), 'a' = ASCII char from the proportional font, 'c' = control.
Layout found so far:
  7Fxx hiragana, 7Exx katakana, 6Axx-70xx kanji/symbols  (glyph)
  same with bit 14 clear (2Axx-3Fxx) or bit 13 clear (4Axx-5Fxx): same glyph, display flags
  40xx / 80xx: ASCII from the proportional font, char = 0x100 - xx  (40C1 '?', 40DF '!', 80CF '1', 80DD '#')
  2BA3: line break
"""
def decode(c):
    hi, lo = c >> 8, c & 0xff
    if c == 0x2ba3:
        return ('a', '…')  # 2BA3 = ellipsis glyph (confirmed in emulator)
    if hi in (0x40, 0x80) and 0x82 <= lo <= 0xe0:
        return ('a', chr(0x100 - lo))
    if 0x20 <= hi <= 0x3f:
        c |= 0x4000
    elif 0x41 <= hi <= 0x5f:
        c |= 0x2000
    hi, lo = c >> 8, c & 0xff
    if hi == 0x7f and lo >= 0xad:
        return ('g', 0xff - lo)
    if hi == 0x7e and lo >= 0xa9:
        return ('g', 83 + 0xff - lo)
    if 0x6a <= hi <= 0x70 and lo >= 0x01:
        g = 169 + (0x70ff - c) - (0x70 - hi)
        if g < 1909:
            return ('g', g)
    return None


def decode_at(d, j):
    """Decode at byte j. Returns (kind, value, length) or None.
    A single byte 0x81-0xFF is a half-width ASCII char (0x100 - byte), e.g. CD = '3'."""
    b = d[j]
    if 0x82 <= b <= 0xe0:
        return ('a', chr(0x100 - b), 1)
    if j + 1 >= len(d):
        return None
    r = decode(b << 8 | d[j + 1])
    if r is None:
        return None
    return (r[0], r[1], 2)
