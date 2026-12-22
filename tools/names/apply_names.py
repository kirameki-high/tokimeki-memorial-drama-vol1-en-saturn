"""Vol. 1 longer player names: patch DISPLAY.BIN (dialogue) and SUBS1.BIN (name entry) in NAUTS/PROG.DPK.
The backup-RAM messages in ITP/OPEN/MENU.BIN (tools/ramtext.py) are written in the same pass.
Port of the Vol. 3 technique (docs/longer-names.md in the Vol. 3 repo). PROG.DPK is rebuilt and moved to the
end of the data track when it grows (relocate.py)."""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import dpk, relocate, build_disc, ramtext

BASE = 0x06035540          # Vol. 1 overlay load address
DISP_AT, DISP_SLOT = 0x06038378, 0xb0

# SUBS1 (name entry): literal-pool words that hold a routine address -> our replacement
REDIRECT = {
    0x0603e818: ('my_textset', [0x060407fc]),                          # typing a letter, field reset
    0x06037e28: ('my_render', [0x0603e7d8, 0x0603e8cc, 0x0603e91c]),   # drawing a name box
    0x0603de58: ('my_del', [0x06040824]),                              # B button (delete)
    0x0603e678: ('my_confirm', [0x06042e64]),                          # names confirmed
    0x0603d4d0: ('my_pencil', [0x06040cec]),                           # after the pencil sprites are placed
}
MAINS = (0x06035808, 0x0603575c)   # SUBS1's main and SUBS1S's, called directly by the main program
TAIL = 0x06056200          # the blob is stored here, in SUBS1.BIN's zero-filled tail (BSS) ...
TAIL_END = 0x0605e5d4      # ... which ends with the file

# Random names the game offers for an empty box: 8-byte SJIS entries. The first box is filled from the
# surname list and the second from the given-name list; in English order the first box is the given
# name, so the lists trade places (each list keeps its slot size; the shorter list repeats to fill).
SURNAMES, N_SUR = 0x060410cd, 237
GIVEN, N_GIV = 0x06041849, 194

def swap_random_names(d):
    a, b = SURNAMES - BASE, GIVEN - BASE
    sur = [bytes(d[a + 8 * i:a + 8 * i + 8]) for i in range(N_SUR)]
    giv = [bytes(d[b + 8 * i:b + 8 * i + 8]) for i in range(N_GIV)]
    assert d[a - 17:a - 2] == b'myoji haittenai' and d[b - 17:b - 2] == b'namae haittenai'
    d[a:a + 8 * N_SUR] = b''.join((giv * 2)[:N_SUR])
    d[b:b + 8 * N_GIV] = b''.join(sur[:N_GIV])

def symbols():
    out = {}
    for l in open(os.path.join(HERE, 'subs1_names.sym')):
        a, _, n = l.split(); out[n] = int(a, 16)
    return out

def patch_subs1(d, kpr_widths):
    d = bytearray(d)
    assert len(d) == TAIL_END - BASE, 'unexpected SUBS1.BIN'
    sym = symbols(); code = bytearray(rd('subs1_names.bin'))
    t = TAIL - BASE
    assert not any(d[t - 4:]) and TAIL + len(code) <= TAIL_END
    for orig, (name, lits) in REDIRECT.items():
        for a in lits:
            o = a - BASE
            assert struct.unpack('>I', d[o:o + 4])[0] == orig, hex(a)
            d[o:o + 4] = struct.pack('>I', sym[name])
    main = struct.unpack('>I', d[0x14:0x18])[0]          # the entry stub's literal names this file's main
    assert main in MAINS, hex(main)
    o = main - BASE; assert d[o:o + 2] == b'\x2f\x86'
    k = sym['F_main'] - sym['stub']; code[k:k + 4] = struct.pack('>I', main)
    k = sym['F_save'] - sym['stub']; code[k:k + 12] = d[o:o + 12]
    d[o:o + 12] = bytes.fromhex('d001402b00090009') + struct.pack('>I', TAIL)   # mov.l @(8),r0; jmp @r0 -> loader
    k = sym['kprw'] - sym['stub']; assert code[k:k + 95] == bytes(95)
    code[k:k + 95] = kpr_widths
    k = sym['S_src'] - sym['stub']; code[k:k + 4] = struct.pack('>I', TAIL)
    d[t:t + len(code)] = code
    swap_random_names(d)
    return bytes(d)

def rd(name): return open(os.path.join(HERE, name), 'rb').read()

# What the hero calls Saki (#虹野さん# in the script): DISPLAY's variable 0 picks one of four strings
# (虹野 / 虹野さん / 沙希 / 沙希ちゃん) by the nickname chosen in the game. Plain ASCII works there as it
# does for the player names, so the four pointers are pointed at English copies placed in the spare
# bytes after our DISPLAY routine.
NICK_TABLE = 0x0604b480
NICKNAMES = ['Nijino', 'Nijino-san', 'Saki', 'Saki-chan']

def patch_display(d):
    d = bytearray(d); p = rd('disp_names.bin'); o = DISP_AT - BASE
    assert len(p) <= DISP_SLOT and d[o:o + 2] == b'\x2f\xe6' and d[o + 6:o + 10] == bytes.fromhex('d025400b'), 'unexpected DISPLAY.BIN'
    d[o:o + len(p)] = p
    a = o + len(p)
    t = NICK_TABLE - BASE
    olds = [struct.unpack('>I', d[t + 4 * i:t + 4 * i + 4])[0] for i in range(4)]
    assert olds == [0x060382ed, 0x060382e4, 0x060382df, 0x060382d4], [hex(x) for x in olds]
    for i, name in enumerate(NICKNAMES):
        b = name.encode() + b'\0'
        assert a + len(b) <= o + DISP_SLOT, 'nicknames do not fit'
        d[a:a + len(b)] = b
        d[t + 4 * i:t + 4 * i + 4] = struct.pack('>I', BASE + a)
        a += len(b)
    return bytes(d)

def apply(img, subs1=True):
    _, fonts = dpk.read(build_disc.read_file(img, 'NAUTS/FONT.DPK'))
    mdb = dict(fonts)['KPRFONT.MDB']
    kpr_widths = bytes(mdb[8 + 4 * i] for i in range(95))    # ASCII 0x20-0x7E, as wrap.load_font
    header, files = dpk.read(build_disc.read_file(img, 'NAUTS/PROG.DPK'))
    out = []
    for name, data in files:
        if name == 'DISPLAY.BIN': data = patch_display(data)
        elif name in ('SUBS1.BIN', 'SUBS1S.BIN') and subs1: data = patch_subs1(data, kpr_widths)
        if name in ramtext.FILES: data = ramtext.patch(name, data)[0]   # backup-RAM messages (same DPK)
        out.append((name, data))
    relocate.relocate(img, 'NAUTS/PROG.DPK', dpk.write(header, out))

if __name__ == '__main__':
    apply(sys.argv[1])
