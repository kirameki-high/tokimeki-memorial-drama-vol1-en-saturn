"""Map voiced text commands to voice clips.
In code order, `c0 6a|6b e3 <spk> <W> e4 f0 <clip>` starts a clip; following commands with `e4 00 01 00 01`
are continuation lines whose text is spoken (and shown) inside that same clip."""
import re
OP = re.compile(rb'\xc0([\x6a\x6b\x6e])\xe3(..)(..)(\xe4(....))?', re.S)

def clips(code):
    """Returns list of dicts: clip (sector offset), speaker, lines [W, W, ...] (head first)."""
    out, cur = [], None
    for m in OP.finditer(code):
        op, spk, w = m.group(1)[0], int.from_bytes(m.group(2), 'big'), int.from_bytes(m.group(3), 'big')
        v = m.group(5)
        if op in (0x6a, 0x6b) and v and v[0] == 0xf0:
            cur = {'clip': int.from_bytes(v[1:], 'big'), 'speaker': spk, 'lines': [w], 'pos': m.start()}
            out.append(cur)
        elif op in (0x6a, 0x6b) and v == b'\x00\x01\x00\x01' and cur is not None:
            cur['lines'].append(w)
    return out
