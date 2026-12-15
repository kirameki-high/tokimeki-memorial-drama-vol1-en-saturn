"""Write the opening/ending movies with English text into a built image (tools/movie/movies.py does the work).
The re-encode takes several minutes, so results are cached in ~/.cache/tokimemo-vol1-movies keyed by the inputs."""
import os, sys, hashlib, struct, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'movie'))
import relocate, cdsector
CACHE = os.path.expanduser('~/.cache/tokimemo-vol1-movies')

def _key(data, mov):
    h = hashlib.sha1(data)
    for f in ('movies.py', 'tm1.c', 'cardlib.py', 'tm.py', 'avi.py'):
        h.update(open(os.path.join(HERE, 'movie', f), 'rb').read())
    h.update(str(mov).encode())
    return h.hexdigest()[:16]

def english(data, mov, log=print):
    os.makedirs(CACHE, exist_ok=True)
    cp = os.path.join(CACHE, _key(data, mov) + '.MOV')
    if os.path.exists(cp): return open(cp, 'rb').read()
    import movies
    cards = [c for c in movies.CARDS if c['mov'] == mov]
    with tempfile.NamedTemporaryFile(suffix='.MOV', delete=False) as t: t.write(data)
    try:
        log('    re-encoding MV00000%d.MOV (several minutes; cached afterwards)' % mov)
        new = movies.process(t.name, cards)
    finally: os.unlink(t.name)
    open(cp, 'wb').write(new)
    return new

def put(img, path, data):
    """write in place when it fits in the file's sectors, else move it to the end of the disc"""
    with open(img, 'rb') as f: rec_off, lba, size = relocate.find_record(f, path)
    room = (size + 2047) // 2048 * 2048
    if len(data) <= room:
        cdsector.patch(img, lba * 2048, data + b'\0' * (room - len(data)))
        cdsector.patch(img, rec_off + 10, struct.pack('<I', len(data)) + struct.pack('>I', len(data)))
        return 'in place'
    relocate.relocate(img, path, data)
    return 'moved'

def apply(img, mv1, mv2, log=print):
    r = []
    for mov, data in ((1, mv1), (2, mv2)):
        r.append('MV00000%d %s' % (mov, put(img, 'NAUTS/MOVIE/MV00000%d.MOV' % mov, english(data, mov, log))))
    return ', '.join(r)
