"""Backup-RAM messages (the save-device menu shown at start when a RAM cartridge is present, "memory full",
format and album warnings). They are stored in ITP.BIN, OPEN.BIN and MENU.BIN (NAUTS/PROG.DPK) in the
game's 2-byte text codes, where plain ASCII bytes are allowed too. Each English line is written over its
Japanese line in place and must fit in the Japanese line's bytes. The "Sys RAM" name is the exception:
it is too long for its slot, so it goes into the spare bytes after the album message and the two
pointer tables that name the devices are pointed at it. The game wraps lines mid-word at 30 characters,
so lines are broken at spaces with a newline byte (0x0a), which the game's text routine honours."""
import struct

# Japanese line (as the game shows it) -> English. {b009} is a control code kept as it is.
LINES = [
    ('%sが使用できません。', "%s can't be used."),
    ('どちらのバックアップRAMを使用しますか?', 'Which backup RAM|should be used?'),
    ('%sが一杯です。セ―ブやアルバムが使用できません。(68以上必要）', '%s is full.|Saving and the album are off.|(needs 68 free)'),
    ('バックアップRAM切替:用意ができたら決定ボタンを押してください。', 'Changing backup RAM: press the confirm button when ready.'),
    ('%sが一杯です。セ―ブ出来ません。(57以上必要）', "%s is full.|Can't save. (needs 57 free)"),
    ('現在の状態で%dつまでセ―ブできます。ゲ―ムを続けますか?', 'You can make %d more saves. Continue the game?'),
    ('%sの全ての記録を消します。よろしいですか?{b009}初期化）', 'Erase everything in %s. OK?{b009}Format)'),
    ('もう一度確認します。%sの全ての記録を消します。よろしいですか?{b009}初期化）', 'Asking once more: erase everything in %s. OK?{b009}Format)'),
    ('%sの全ての記録を消しています。{b009}初期化中）', 'Erasing everything in %s.{b009}Formatting)'),
    ('%sの全ての記録を消すことができませんでした。{b009}初期化できませんでした）', "Couldn't erase %s.{b009}Format failed)"),
    ('%sの全ての記録を消しました。{b009}初期化しました）', 'Erased everything in %s.{b009}Formatted)'),
    ('このままの状態でゲ―ムを続けますか?', 'Continue the game like this?'),
    ('バックアップRAMが使用できません。', "Backup RAM can't be used."),
    ('カ―トリッジRAM', 'Cartridge RAM'),
    ('セガサタ―ン本体の保存デ―タ管理画面で、他のゲ―ムの記録を消すか', "In the Saturn memory manager,|delete other games' data"),
    ('またはカ―トリッジRAMにコピ―して、ゲ―ムを再スタ―トして下さい。', 'or copy it to cartridge RAM, then restart the game.'),
    ('LボタンまたはRボタンを押したままリセットボタンを押すと保存デ―タ管理画面へ進みます。',
     'Hold L or R and press Reset to open the memory manager.'),
    ('セガサタ―ン本体の保存デ―タ管理画面で、バックアップRAMを確認してください。', "Check the backup RAM in the|Saturn memory manager."),
    ('バックアップRAMに空きがありません。セ―ブやアルバムが使用できません。(68以上必要）',
     'Backup RAM is full.|Saving and the album are off.|(needs 68 free)'),
    ('本体RAMに空きがないのでアルバムが使用できません。(11以上必要）', 'System RAM is full, so the album is off. (needs 11 free)'),
    ('アルバムデ―タが使用できません。アルバムデ―タを消去します。', "Album data can't be used.|It will be erased."),
    ('はい', 'Yes'),
    ('いいえ', 'No'),
]
SYSTEM = ('本体RAM', 'System RAM')       # moved: see the module docstring
FILES = ('ITP.BIN', 'OPEN.BIN', 'MENU.BIN')

def _table():
    import os
    from jpenc import table, code
    t = table()
    return t, code

def encode(s):
    """Game text codes: kana/kanji as 2-byte codes (high bit set), ASCII as single bytes, {xxxx} literal."""
    import re
    t, _ = _table()
    out = b''; i = 0
    while i < len(s):
        m = re.match(r'\{([0-9a-f]{4})\}', s[i:])
        if m: out += bytes.fromhex(m.group(1)); i += 6; continue
        c = s[i]; i += 1
        if c == '|': out += b'\n'; continue
        if ord(c) < 0x80: out += c.encode(); continue
        g = t[c]
        if g < 83: hi, lo = 0x81, g + 1
        elif g < 168: hi, lo = 0x82, g - 83 + 1
        else: k = g - 168; hi, lo = 0x90 + k // 255, k % 255
        out += bytes([hi, lo])
    return out

def decode(b):
    """Game text codes -> text ({xxxx} for codes that are not characters). Punctuation carries a 0x40 flag."""
    from vox import glyph
    t, _ = _table(); inv = {g: c for c, g in t.items()}
    s = ''; i = 0
    while i < len(b):
        c = b[i]
        if c < 0x80: s += chr(c); i += 1; continue
        if i + 1 >= len(b): s += '{%02x}' % c; break
        r = glyph(c, b[i + 1])
        s += '{%02x%02x}' % (c, b[i + 1]) if r is None else (r[1] if r[0] == 'a' else inv.get(r[1], '?')); i += 2
    return s

def strings(d):
    """(start, end) of every NUL-terminated string (2-byte codes respected)."""
    out = []
    i = 1
    while i < len(d):
        if d[i] and not d[i - 1]:
            j = i
            while j < len(d) and d[j]: j += 1 if d[j] < 0x80 else 2
            out.append((i, j)); i = j
        i += 1
    return out

WIDTH = 30          # the game wraps message lines at 30 characters, mid-word; we break them at spaces

def wrap(en):
    """Break English at spaces into lines of at most WIDTH characters ('|' = newline in the game).
    %s counts as the longest device name (13) and %d as 2. The part after {b009} is its own line."""
    if '|' in en: return en                # broken by hand
    def w(t): return len(t.replace('%s', 'x' * 13).replace('%d', 'xx').replace('{b009}', ''))
    head, sep, tail = en.partition('{b009}')
    lines, cur = [], ''
    for word in head.split(' '):
        if cur and w(cur + ' ' + word) > WIDTH: lines.append(cur); cur = word
        else: cur = cur + ' ' + word if cur else word
    lines.append(cur)
    return '|'.join(lines) + sep + tail

def find_all(d, b):
    out, i = [], d.find(b)
    while i >= 0: out.append(i); i = d.find(b, i + 1)
    return out

def patch(name, d):
    d = bytearray(d); n = 0
    strs = strings(d)
    alb = None
    for jp, en in LINES:
        e = encode(wrap(en) if len(en) > 13 else en) + b'\0'
        hits = [(i, k) for i, k in strs if decode(bytes(d[i:k])) == jp]
        if not hits:                       # a line right after a pointer table (no NUL before it)
            for i, k in strs:
                for a in range(i, k, 4):
                    if a % 4 == 0 and decode(bytes(d[a:k])) == jp: hits.append((a, k))
        assert hits, (name, jp)
        for i, k in hits:
            assert len(e) <= k - i + 1, (en, len(e), k - i + 1)
            d[i:k + 1] = e + b'\0' * (k + 1 - i - len(e)); n += 1
            if jp == LINES[-3][0]: alb = (i, k + 1)
    # "System RAM": put it after the album message, re-point the device tables
    j = encode(SYSTEM[0]) + b'\0'
    old = [i for i, k in strs if decode(bytes(d[i:k])) == SYSTEM[0]]
    assert len(old) == 1, (name, old)
    old = old[0]
    k = (old + len(j) + 15 + 3) & ~3       # the device table follows "Cartridge RAM" (16-byte slot), 4-aligned
    v, w = struct.unpack('>II', d[k:k + 8]); assert w - v == 8, (name, hex(k))
    base = v - old
    new = alb[0] + len(encode(wrap(LINES[-3][1]))) + 1
    s = encode(SYSTEM[1]) + b'\0'
    assert not any(d[new:new + len(s)]) and new + len(s) <= alb[1]
    d[new:new + len(s)] = s
    refs = [i for i in range(0, len(d) - 3, 4) if struct.unpack('>I', d[i:i + 4])[0] == base + old]
    assert len(refs) == 2, (name, refs)
    for i in refs: d[i:i + 4] = struct.pack('>I', base + new)
    d[old:old + len(j)] = encode('Sys') + b'\0' * (len(j) - 3)   # old copy unused now
    return bytes(d), n

if __name__ == '__main__':
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dpk
    h, e = dpk.read(open(sys.argv[1], 'rb').read())
    for n, d in e:
        if n in FILES: print(n, patch(n, d)[1])
