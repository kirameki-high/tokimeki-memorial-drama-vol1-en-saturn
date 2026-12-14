"""Decoder for XDT 0x8030/0x8031 image chunks (16-bit 'shape' codec), reconstructed from the
game's routine at 0x0604D8F0 / driver 0x0604DBF8 (DISPLAY.BIN).
Output: list of 16-bit VDP1 colours (BGR555|0x8000, 0 = transparent), width*height."""
import struct

class Stream:
    def __init__(self, d, p=0):
        self.d, self.p = d, p
    def b(self):
        v = self.d[self.p]; self.p += 1; return v
    def count(self):                       # 0x0604D870
        b = self.b()
        if not b & 0x80: return b
        if b & 0x40: return ((b & 63) << 16) | (self.b() << 8) | self.b()
        return ((b & 63) << 8) | self.b()

class Cache:                               # 64-slot LRU, 0x0604D724/758/774
    def __init__(self):
        self.col = [0] * 64
        self.nxt = [(i + 1) % 64 for i in range(64)]
        self.prv = [(i - 1) % 64 for i in range(64)]
        self.head = 0
    def insert(self, c):
        self.head = self.nxt[self.head]; self.col[self.head] = c; return self.head
    def get(self, i):
        h = self.head
        if i != h:
            n, p = self.nxt[i], self.prv[i]
            self.prv[n] = p; self.nxt[p] = n
            hn = self.nxt[h]
            self.prv[hn] = i; self.nxt[i] = hn; self.nxt[h] = i; self.prv[i] = h
            self.head = i
        return self.col[i]

def rgb2vdp(c):
    return (c & 0x3e0) | ((c & 31) << 10) | ((c >> 10) & 31)

def read_color(s, cache):                  # 0x0604D7D4
    b = s.b()
    if b & 0x80:
        c = cache.get((b & 0x7f) >> 1)
        if b & 1: c |= 0x400
        return c
    c = rgb2vdp((b << 8) | s.b())
    cache.insert(c & 0x7bff)
    return c

def decode(data, width, height, start=0, trace=None):
    s = Stream(data, start)
    flag = 0
    if data[start] == 0xff: flag = 1; s.p += 1
    out = [0] * (width * height)
    def fill(pos, col, n):
        for k in range(n):
            if 0 <= pos + k < len(out): out[pos + k] = col
    pos = s.count()
    remaining = width * height - pos
    cache = Cache()
    while remaining > 0:
        c = read_color(s, cache)
        col = c & 0x7bff
        if col: col |= 0x8000
        if (c & 0x400) and not flag:
            n = s.count(); fill(pos, col, n); n += s.count()
        else:
            if c & 0x400: col |= 0x8000
            n = shape(s, out, pos, col, width, fill)
        if trace is not None: trace.append((pos, c, n))
        pos += n; remaining -= n
    return out, s.p

def shape(s, out, dst, col, W, fill):      # 0x0604D8F0
    b = s.b()
    if b & 0x40:
        r10 = b & 31
        if b & 0x80: r10 = (r10 << 8) | s.b()
        fill(dst, col, r10)
        if b & 0x20: return r10
        return r10 + s.count()
    r10 = b & 63
    if b & 0x80: r10 = (r10 << 8) | s.b()
    fill(dst, col, r10)
    first = r10
    delta = 0; r9 = 0
    while True:
        b = s.b(); op = b >> 6
        if op == 1:
            delta = W; r9 = b & 15
            if b & 0x20: r9 = (r9 << 8) | s.b()
            if b & 0x10: r9 = -r9
            reps = 1
        elif op == 3:
            delta = W - 1 if b & 0x20 else W + 1
            r9 = b & 7
            if b & 0x10: r9 = (r9 << 8) | s.b()
            if b & 8: r9 = -r9
            reps = 1
        elif op == 2:
            reps = (b & 63) + 1
        else:
            sub = b >> 4
            if sub == 0: return first + (b & 15)
            if sub == 1:
                if not b & 8: return first + (((b & 7) << 8) | s.b())
                return first + (((b & 7) << 16) | (s.b() << 8) | s.b())
            delta = W + 2 if sub == 2 else W - 2
            r9 = b & 3
            if b & 8: r9 = (r9 << 8) | s.b()
            if b & 4: r9 = -r9
            reps = 1
        for _ in range(reps):
            r10 += r9; dst += delta
            fill(dst, col, r10)

# ---------------------------------------------------------------- encoder
def _count(n):
    if n < 0x80: return bytes([n])
    if n < 0x4000: return bytes([0x80 | (n >> 8), n & 0xff])
    assert n < 0x400000
    return bytes([0xc0 | (n >> 16), (n >> 8) & 0xff, n & 0xff])

def vdp2rgb(c):
    return ((c & 31) << 10) | (c & 0x3e0) | ((c >> 10) & 31)

def _step(dx, dr):
    """Bytes for one shape step: start moves dx, span length changes by dr. None if not encodable."""
    a = abs(dr); neg = dr < 0
    if dx == 0:
        if a < 16: return bytes([0x40 | (0x10 if neg else 0) | a])
        if a < 0x1000: return bytes([0x60 | (0x10 if neg else 0) | (a >> 8), a & 0xff])
    elif dx in (1, -1):
        b = 0xc0 | (0x20 if dx == -1 else 0) | (8 if neg else 0)
        if a < 8: return bytes([b | a])
        if a < 0x800: return bytes([b | 0x10 | (a >> 8), a & 0xff])
    elif dx in (2, -2):
        b = (0x20 if dx == 2 else 0x30) | (4 if neg else 0)
        if a < 4: return bytes([b | a])
        if a < 0x400: return bytes([b | 8 | (a >> 8), a & 0xff])
    return None

def encode(pix, width, height):
    """pix: list of VDP colours (BGR555|0x8000 or 0). Bit 10 (blue LSB) is dropped by the format."""
    W, N = width, width * height
    img = [(p & 0x7bff) | (0x8000 if p & 0x7bff else 0) for p in pix]
    cov = bytearray(N)
    out = bytearray()
    cache = Cache()
    def color_token(col):
        key = col & 0x7bff
        if key in cache.col and cache.col.index(key) is not None:
            # any slot holding the key works; prefer the first match
            i = cache.col.index(key)
            cache.get(i)
            return bytes([0x80 | (i << 1)])
        cache.insert(key)
        return struct.pack('>H', vdp2rgb(key) & 0x7ffe)   # file bit0 = VDP bit10 = 0 -> shape mode
    def runlen(p, col, limit):
        n = 0
        while p + n < limit and not cov[p + n] and img[p + n] == col: n += 1
        return n
    pos = 0
    while pos < N and cov[pos]: pos += 1
    out += _count(pos)
    while pos < N:
        col = img[pos]; y, x = divmod(pos, W)
        tok = color_token(col)
        L = runlen(pos, col, (y + 1) * W)
        for k in range(L): cov[pos + k] = 1
        steps = []
        x0, ln, yy = x, L, y
        while yy + 1 < height:
            best = None
            for dx in (0, 1, -1, 2, -2):
                nx = x0 + dx
                if not 0 <= nx < W: continue
                q = (yy + 1) * W + nx
                if cov[q] or img[q] != col: continue
                l2 = runlen(q, col, (yy + 2) * W)
                if _step(dx, l2 - ln) is None: continue
                if best is None or l2 > best[1]: best = (dx, l2)
            if best is None: break
            dx, l2 = best
            q = (yy + 1) * W + x0 + dx
            for k in range(l2): cov[q + k] = 1
            steps.append((dx, l2 - ln)); x0 += dx; ln = l2; yy += 1
        nxt = pos + L
        while nxt < N and cov[nxt]: nxt += 1
        extra = nxt - (pos + L)
        body = bytearray(tok)
        if not steps:
            if extra == 0 and L < 32: body.append(0x60 | L)
            elif extra == 0 and L < 0x2000: body += bytes([0xe0 | (L >> 8), L & 0xff])
            elif L < 32: body.append(0x40 | L); body += _count(extra)
            else: body += bytes([0xc0 | (L >> 8), L & 0xff]); body += _count(extra)
        else:
            body += bytes([L]) if L < 64 else bytes([0x80 | (L >> 8), L & 0xff])
            i = 0
            while i < len(steps):
                j = i
                while j + 1 < len(steps) and steps[j + 1] == steps[i] and j + 1 - i < 64: j += 1
                body += _step(*steps[i])
                if j > i: body.append(0x80 | (j - i - 1))
                i = j + 1
            if extra < 16: body.append(extra)
            elif extra < 0x800: body += bytes([0x10 | (extra >> 8), extra & 0xff])
            else: body += bytes([0x18 | (extra >> 16), (extra >> 8) & 0xff, extra & 0xff])
        out += body
        pos = nxt
    return bytes(out)

# ---------------------------------------------------------------- XDT container helpers
def chunk_table(x):
    t = struct.unpack('>I', x[0:4])[0]
    ents = []
    i = t
    while True:
        o, s = struct.unpack('>II', x[i:i + 8]); ents.append((o & 0x7fffffff, s, o & 0x80000000)); i += 8
        if o & 0x80000000: break
    return t, ents

def replace_image(x, chunk_off, new_stream):
    """Return a new XDT with the 0x8031 image chunk at chunk_off re-encoded; later chunks shift."""
    t, ents = chunk_table(x)
    k = [e[0] for e in ents].index(chunk_off)
    o, s, fl = ents[k]
    ch = x[o:o + s]
    assert ch[0:2] == b'\x80\x31', ch[:4].hex()
    field = struct.unpack('>I', ch[8:12])[0]
    trailer = ch[8 + field:]
    st = bytes(new_stream) + b'\0' * (-len(new_stream) % 4)
    newch = ch[:8] + struct.pack('>I', len(st) + 4) + st + trailer
    delta = len(newch) - s
    out = bytearray(x[:o] + newch + x[o + s:])
    for j, (oo, ss, ff) in enumerate(ents):
        noo = oo + delta if oo > o else oo
        nss = len(newch) if j == k else ss
        out[t + 8 * j:t + 8 * j + 8] = struct.pack('>II', noo | ff, nss)
    return bytes(out)
