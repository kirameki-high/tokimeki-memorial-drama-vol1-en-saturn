import ctypes, struct, os, subprocess, numpy as np, avi
_D = os.path.dirname(os.path.abspath(__file__)); _SO = os.path.join(_D, 'libtm1.so')
if not os.path.exists(_SO) or os.path.getmtime(_SO) < os.path.getmtime(os.path.join(_D, 'tm1.c')):
    subprocess.check_call(['gcc', '-O2', '-shared', '-fPIC', '-o', _SO, os.path.join(_D, 'tm1.c')])
L = ctypes.CDLL(_SO)
L.tm1_encode.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_double, ctypes.c_void_p, ctypes.c_int]
W, H = 288, 144
def hdr(c):
    hs = ((c[0] >> 5) | (c[0] << 3)) & 0x7f
    return hs, [c[i] ^ c[i+1] for i in range(1, hs)]
def scramble(c0, hb, first_data):
    """rebuild header bytes so they decode to hb given the first data byte"""
    hs = len(hb) + 1
    buf = [0] * (hs + 1); buf[0] = c0; buf[hs] = first_data
    for i in range(hs - 1, 0, -1): buf[i] = hb[i-1] ^ buf[i+1]
    return bytes(buf[:hs])
def frames(path):
    d = open(path, 'rb').read()
    return d, [c for c in avi.chunks(d) if c[1] == b'00dc']
def decode(c, frame):
    """c: chunk bytes; frame: np.uint16 array modified in place. returns (kind, consumed, total)"""
    hs, hb = hdr(c)
    if hb[0] == 0: return 'nop', 0, len(c) - hs
    fl = hb[11]; key = 1 if (hb[10] >= 2 and not (fl & 8)) or (fl & 16) or hb[10] < 2 else 0
    data = c[hs:]
    buf = ctypes.create_string_buffer(bytes(data), len(data))
    n = L.tm1_decode_c(buf, len(data), key, frame.ctypes.data, hb[0])
    return ('key' if key else 'inter'), n, len(data)
