import struct
def walk(d, p, end, out, depth=0):
    while p + 8 <= end:
        tag = d[p:p+4]; ln = struct.unpack('<I', d[p+4:p+8])[0]
        if tag in (b'RIFF', b'LIST'):
            out.append((depth, tag + d[p+8:p+12], p, ln))
            walk(d, p+12, p+8+ln, out, depth+1)
        else:
            out.append((depth, tag, p, ln))
        p += 8 + ln + (ln & 1)
    return out
def chunks(d):
    return walk(d, 0, len(d), [])
if __name__ == '__main__':
    import sys
    d = open(sys.argv[1], 'rb').read()
    ch = chunks(d)
    for x in ch[:40]: print(x)
    from collections import Counter
    print(Counter(c[1] for c in ch))
