"""Minimal SH-2 disassembler (enough to read decompression routines)."""
import struct, sys
def dis1(d, a, base=0):
    op = struct.unpack('>H', d[a:a+2])[0]
    n = (op >> 8) & 15; m = (op >> 4) & 15; i8 = op & 0xff; s8 = i8 - 256 if i8 > 127 else i8
    hi = op >> 12; lo4 = op & 15; lo8 = op & 0xff
    R = lambda x: 'r%d' % x
    pc = a + base
    if hi == 0xE: return 'mov #%d,%s' % (s8, R(n))
    if hi == 0x9:
        t = pc + 4 + i8 * 2; v = struct.unpack('>H', d[t-base:t-base+2])[0] if 0 <= t-base < len(d)-1 else None
        return 'mov.w @(0x%x),%s ; =0x%s' % (t, R(n), '%04x' % v if v is not None else '?')
    if hi == 0xD:
        t = (pc & ~3) + 4 + i8 * 4; v = struct.unpack('>I', d[t-base:t-base+4])[0] if 0 <= t-base < len(d)-3 else None
        return 'mov.l @(0x%x),%s ; =0x%s' % (t, R(n), '%08x' % v if v is not None else '?')
    if hi == 0x7: return 'add #%d,%s' % (s8, R(n))
    if hi == 0xA: d12 = op & 0xfff; d12 = d12 - 4096 if d12 > 2047 else d12; return 'bra 0x%x' % (pc + 4 + d12 * 2)
    if hi == 0xB: d12 = op & 0xfff; d12 = d12 - 4096 if d12 > 2047 else d12; return 'bsr 0x%x' % (pc + 4 + d12 * 2)
    if hi == 0x8:
        sub = n
        tbl = {0x9: 'bt', 0xB: 'bf', 0xD: 'bt/s', 0xF: 'bf/s'}
        if sub in tbl: return '%s 0x%x' % (tbl[sub], pc + 4 + s8 * 2)
        if sub == 0x8: return 'cmp/eq #%d,r0' % s8
        if sub == 0x0: return 'mov.b r0,@(%d,%s)' % (op & 15, R(m))
        if sub == 0x1: return 'mov.w r0,@(%d,%s)' % ((op & 15) * 2, R(m))
        if sub == 0x4: return 'mov.b @(%d,%s),r0' % (op & 15, R(m))
        if sub == 0x5: return 'mov.w @(%d,%s),r0' % ((op & 15) * 2, R(m))
    if hi == 0xC:
        tbl = {0x8: 'tst #0x%x,r0', 0x9: 'and #0x%x,r0', 0xA: 'xor #0x%x,r0', 0xB: 'or #0x%x,r0'}
        if n in tbl: return tbl[n] % i8
        if n == 7: return 'mova @(0x%x),r0' % ((pc & ~3) + 4 + i8 * 4)
        if n == 4: return 'mov.b @(%d,gbr),r0' % i8
        if n == 5: return 'mov.w @(%d,gbr),r0' % (i8*2)
        if n == 6: return 'mov.l @(%d,gbr),r0' % (i8*4)
        if n == 0: return 'mov.b r0,@(%d,gbr)' % i8
        if n == 1: return 'mov.w r0,@(%d,gbr)' % (i8*2)
        if n == 2: return 'mov.l r0,@(%d,gbr)' % (i8*4)
        if n == 3: return 'trapa #%d' % i8
    if hi == 0x5: return 'mov.l @(%d,%s),%s' % (lo4 * 4, R(m), R(n))
    if hi == 0x1: return 'mov.l %s,@(%d,%s)' % (R(m), lo4 * 4, R(n))
    if hi == 0x6:
        t = ['mov.b @%s,%s', 'mov.w @%s,%s', 'mov.l @%s,%s', 'mov %s,%s', 'mov.b @%s+,%s', 'mov.w @%s+,%s', 'mov.l @%s+,%s', 'not %s,%s',
             'swap.b %s,%s', 'swap.w %s,%s', 'negc %s,%s', 'neg %s,%s', 'extu.b %s,%s', 'extu.w %s,%s', 'exts.b %s,%s', 'exts.w %s,%s'][lo4]
        return t % (R(m), R(n))
    if hi == 0x2:
        t = ['mov.b %s,@%s', 'mov.w %s,@%s', 'mov.l %s,@%s', '?%s%s', 'mov.b %s,@-%s', 'mov.w %s,@-%s', 'mov.l %s,@-%s', 'div0s %s,%s',
             'tst %s,%s', 'and %s,%s', 'xor %s,%s', 'or %s,%s', 'cmp/str %s,%s', 'xtrct %s,%s', 'mulu.w %s,%s', 'muls.w %s,%s'][lo4]
        return t % (R(m), R(n))
    if hi == 0x3:
        t = ['cmp/eq', '?', 'cmp/hs', 'cmp/ge', 'div1', 'dmulu.l', 'cmp/hi', 'cmp/gt', 'sub', '?', 'subc', 'subv', 'add', 'dmuls.l', 'addc', 'addv'][lo4]
        return '%s %s,%s' % (t, R(m), R(n))
    if hi == 0x0:
        if op == 0x0009: return 'nop'
        if op == 0x000b: return 'rts'
        if op == 0x0008: return 'clrt'
        if op == 0x0018: return 'sett'
        if op == 0x0019: return 'div0u'
        if op == 0x0028: return 'clrmac'
        if lo4 == 0x7: return 'mul.l %s,%s' % (R(m), R(n))
        if lo4 == 0x4: return 'mov.b %s,@(r0,%s)' % (R(m), R(n))
        if lo4 == 0x5: return 'mov.w %s,@(r0,%s)' % (R(m), R(n))
        if lo4 == 0x6: return 'mov.l %s,@(r0,%s)' % (R(m), R(n))
        if lo4 == 0xC: return 'mov.b @(r0,%s),%s' % (R(m), R(n))
        if lo4 == 0xD: return 'mov.w @(r0,%s),%s' % (R(m), R(n))
        if lo4 == 0xE: return 'mov.l @(r0,%s),%s' % (R(m), R(n))
        if lo8 == 0x29: return 'movt %s' % R(n)
        if lo8 == 0x23: return 'braf %s' % R(n)
        if lo8 == 0x03: return 'bsrf %s' % R(n)
        if lo8 == 0x0a: return 'sts mach,%s' % R(n)
        if lo8 == 0x1a: return 'sts macl,%s' % R(n)
        if lo8 == 0x2a: return 'sts pr,%s' % R(n)
        if lo8 == 0x02: return 'stc sr,%s' % R(n)
        if lo8 == 0x12: return 'stc gbr,%s' % R(n)
    if hi == 0x4:
        t = {0x00: 'shll', 0x01: 'shlr', 0x04: 'rotl', 0x05: 'rotr', 0x08: 'shll2', 0x09: 'shlr2', 0x18: 'shll8', 0x19: 'shlr8',
             0x28: 'shll16', 0x29: 'shlr16', 0x20: 'shal', 0x21: 'shar', 0x24: 'rotcl', 0x25: 'rotcr', 0x10: 'dt', 0x11: 'cmp/pz',
             0x15: 'cmp/pl', 0x2b: 'jmp @', 0x0b: 'jsr @', 0x22: 'sts.l pr,@-', 0x26: 'lds.l @+pr,', 0x1e: 'ldc gbr,', 0x1b: 'tas.b @'}
        if lo8 in t: return '%s %s' % (t[lo8], R(n))
        if lo4 == 0xF: return 'mac.w @%s+,@%s+' % (R(m), R(n))
        if lo4 == 0xC: return 'shad %s,%s' % (R(m), R(n))
    return '.word 0x%04x' % op

def dump(d, start, end, base=0, out=sys.stdout):
    for a in range(start, end, 2):
        out.write('%06x: %04x  %s\n' % (a + base, struct.unpack('>H', d[a:a+2])[0], dis1(d, a, base)))

if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    dump(d, int(sys.argv[2], 16), int(sys.argv[3], 16))
