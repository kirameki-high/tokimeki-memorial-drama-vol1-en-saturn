"""Patch Tokimeki Memorial Drama Series Vol. 1: Nijiiro no Seishun (Sega Saturn, Japan) into English.

    python patch.py "path/to/your/game folder"
    python patch.py "path/to/the game.cue"

Give the folder that holds your .cue/.bin files (or the .cue file itself). The disc is
built into a new folder next to it, named after the disc with " [English]" added: Track 1 is
rebuilt with the English from translations/, Track 2 (audio) and the .cue are copied as they are.
Your original files are never changed.

Options:
  -o FOLDER    write the English discs to FOLDER instead
  -f           replace English discs that are already there
  --tl DIR     use these translations instead of translations/
"""
import argparse, os, re, shutil, sys, time

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))


def cue_files(cue):
    """The files a .cue refers to, in order."""
    out = []
    for line in open(cue, encoding='utf-8', errors='replace'):
        m = re.match(r'\s*FILE\s+"?(.*?)"?\s+(BINARY|MOTOROLA|WAVE|MP3|AIFF)\s*$', line, re.I)
        if m: out.append(os.path.join(os.path.dirname(cue), m.group(1)))
    return out


def is_vol1(track1):
    """True for Track 1 of Nijiiro no Seishun: the Saturn header's product number is T-9522G."""
    with open(track1, 'rb') as f:
        head = f.read(0x60)
    return b'SEGA SEGASATURN' in head and b'T-9522G' in head


def find_cues(paths):
    cues = []
    for p in paths:
        if os.path.isdir(p):
            cues += sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith('.cue'))
        elif p.lower().endswith('.cue'):
            cues.append(p)
        else:
            sys.exit('%s: give a folder or a .cue file' % p)
    return cues


def main():
    ap = argparse.ArgumentParser(description='Patch Nijiiro no Seishun (Saturn) into English.')
    ap.add_argument('paths', nargs='+', help='folders with your .cue/.bin files, or .cue files')
    ap.add_argument('-o', dest='out', help='write the English discs to this folder')
    ap.add_argument('-f', dest='force', action='store_true', help='replace English discs already there')
    ap.add_argument('--tl', help='translations folder (default: translations/)')
    a = ap.parse_args()

    import build_disc
    cues = find_cues(a.paths)
    if not cues: sys.exit('No .cue files found.')
    done = 0
    for cue in cues:
        files = cue_files(cue)
        if not files or not os.path.exists(files[0]):
            print('skipped %s: its Track 1 file is missing' % os.path.basename(cue)); continue
        if not is_vol1(files[0]):
            print('skipped %s: not Nijiiro no Seishun (T-9522G)' % os.path.basename(cue)); continue
        build_disc.disc_number(files[0])  # checks it is a NAUTS disc
        name = os.path.splitext(os.path.basename(cue))[0]
        dest = a.out or os.path.join(os.path.dirname(os.path.abspath(cue)), name + ' [English]')
        os.makedirs(dest, exist_ok=True)
        track1 = os.path.join(dest, os.path.basename(files[0]))
        if os.path.exists(track1) and not a.force:
            print('skipped %s: %s already exists (use -f to replace it)' % (name, track1)); continue
        print(os.path.basename(cue))
        t = time.time()
        build_disc.build(files[0], track1, a.tl, log=lambda s: print('  ' + s))
        for f in files[1:]:
            shutil.copyfile(f, os.path.join(dest, os.path.basename(f)))
        shutil.copyfile(cue, os.path.join(dest, os.path.basename(cue)))
        print('  -> %s (%.0f s)' % (dest, time.time() - t))
        done += 1
    print('Done: %d disc(s).' % done if done else 'Nothing was patched.')


if __name__ == '__main__':
    main()
