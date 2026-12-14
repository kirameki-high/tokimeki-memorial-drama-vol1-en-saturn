"""Make the release patches: one xdelta per disc, plus checksums.txt.

    python tools/make_xdelta.py "Disc 1 (Track 1).bin" "Disc 1 EN (Track 1).bin" "Disc 2 (Track 1).bin" "Disc 2 EN (Track 1).bin" [-o patches]

Give pairs of original and English Track 1 files. Needs xdelta3 on the PATH. patches/ is git-ignored:
upload its files to a GitHub release, don't commit them."""
import argparse, hashlib, os, subprocess, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_disc


def sums(path):
    crc, md5, sha = 0, hashlib.md5(), hashlib.sha1()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            crc = zlib.crc32(b, crc); md5.update(b); sha.update(b)
    return '%d bytes  CRC32 %08X  MD5 %s  SHA-1 %s' % (os.path.getsize(path), crc, md5.hexdigest(), sha.hexdigest())


ap = argparse.ArgumentParser(); ap.add_argument('bins', nargs='+'); ap.add_argument('-o', default='patches')
a = ap.parse_args()
if len(a.bins) % 2: sys.exit('give original / English pairs')
os.makedirs(a.o, exist_ok=True)
lines = []
for orig, en in zip(a.bins[::2], a.bins[1::2]):
    n = build_disc.disc_number(orig)
    patch = os.path.join(a.o, 'Tabidachi_no_Uta_EN_Disc%s.xdelta' % n)
    subprocess.run(['xdelta3', '-e', '-9', '-f', '-s', orig, en, patch], check=True)
    lines += ['Disc %s original Track 1   %s' % (n, sums(orig)),
              'Disc %s English Track 1    %s' % (n, sums(en)),
              'Disc %s patch              %s' % (n, sums(patch))]
open(os.path.join(a.o, 'checksums.txt'), 'w').write('\n'.join(lines) + '\n')
print('\n'.join(lines))
