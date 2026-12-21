"""Bring this repository up to date from the translation workspace (the project's shared vol1/ folder).

    python tools/sync_workspace.py /mnt/project-files/vol1 [-n]

The workspace keeps the translation and the tools in a flat layout; this copies them into the repository
layout and prints what changed. Review with `git diff`, then commit.

    workspace                       repository
    script.tsv, voice.tsv,          translations/   (or tl/ or translations/, whichever copy is newest)
    names.tsv
    glyph_table.tsv (kanji 169+)    tools/glyph_table.tsv (rows updated by glyph number; kana rows kept)
    tools/*.py                      tools/
    tools/names/, movie/, fonts/    the same folders   (no caches or built libraries;
                                    the repository's own tools/names/README.md is kept)
    notes/*.md                      docs/notes/

In tools, lines that write debug files to /tmp are dropped. Never copied: disc images, patch/ (xdelta files go to GitHub releases), *.secpatch, tl/ and vtl/
chunks (working files, already merged into script.tsv and voice.tsv), the workspace tarball, emulator/, screens/.

-n only lists the changes.
"""
import argparse, glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# workspace-only scripts with paths of their own machine
WS_ONLY = {'vmerge.py'}
KEEP = {os.path.join('tools', 'names', 'README.md')}
TMP_WRITE = re.compile(rb"open\(\s*['\"]/tmp/")
SKIP_EXT = ('.pyc', '.o', '.elf', '.so', '.dylib', '.dll', '.iso', '.cue', '.img', '.chd', '.xdelta', '.secpatch')


def newest(ws, name):
    """The workspace sheet: the newest of NAME, tl/NAME and translations/NAME."""
    c = [p for p in (os.path.join(ws, name), os.path.join(ws, 'tl', name), os.path.join(ws, 'translations', name))
         if os.path.exists(p)]
    return max(c, key=os.path.getmtime) if c else os.path.join(ws, name)


def pairs(ws):
    for f in ('script.tsv', 'voice.tsv', 'names.tsv'):
        yield newest(ws, f), os.path.join('translations', f)
    yield os.path.join(ws, 'translations', 'VERSION'), os.path.join('translations', 'VERSION')
    for f in sorted(glob.glob(os.path.join(ws, 'tools', '*.py'))):
        if os.path.basename(f) not in WS_ONLY:
            yield f, os.path.join('tools', os.path.basename(f))
    for sub in ('names', 'movie', 'fonts'):
        for f in sorted(glob.glob(os.path.join(ws, 'tools', sub, '*'))):
            if os.path.isfile(f) and not f.endswith(SKIP_EXT):
                yield f, os.path.join('tools', sub, os.path.basename(f))
    for f in sorted(glob.glob(os.path.join(ws, 'notes', '*.md'))):
        yield f, os.path.join('docs', 'notes', os.path.basename(f))


def content(src):
    """The file's bytes; in Python tools, workspace debug lines that write to /tmp are dropped
    (they break the build on Windows)."""
    data = open(src, 'rb').read()
    if src.endswith('.py'):
        data = b''.join(l for l in data.splitlines(True) if not TMP_WRITE.search(l))
    return data


def table(path):
    lines = open(path, encoding='utf-8').read().splitlines()
    return lines[0], {int(l.split('\t')[0]): l.split('\t') for l in lines[1:] if l.strip()}


def merge_glyphs(src, dst, dry):
    """Copy the workspace's characters into the repo table, which also holds the kana rows the build needs."""
    head, rows = table(dst)
    width = len(head.split('\t'))
    changed = 0
    for g, cols in table(src)[1].items():
        old = rows.get(g)
        if old is None or old[1] != cols[1]:
            new = (cols + [''] * width)[:width] if old is None else [old[0], cols[1]] + old[2:]
            if len(cols) > 2 and len(new) > 2: new[2] = cols[2]
            rows[g] = new; changed += 1
    if changed and not dry:
        with open(dst, 'w', encoding='utf-8', newline='\n') as f:
            f.write(head + '\n' + ''.join('\t'.join(rows[g]) + '\n' for g in sorted(rows)))
    return changed


def translated(path, col):
    lines = open(path, encoding='utf-8').read().splitlines()
    i = lines[0].split('\t').index(col)
    rows = [l.split('\t') for l in lines[1:] if l.strip()]
    return sum(1 for r in rows if len(r) > i and r[i].strip()), len(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('workspace', help='the vol1/ workspace folder')
    ap.add_argument('-n', dest='dry', action='store_true', help='only list the changes')
    a = ap.parse_args()
    ws = os.path.abspath(a.workspace)
    if not os.path.exists(os.path.join(ws, 'script.tsv')):
        sys.exit('%s: no script.tsv, not the vol1 workspace' % ws)

    changes = []
    for src, rel in pairs(ws):
        if rel in KEEP or not os.path.exists(src): continue
        dst = os.path.join(ROOT, rel)
        data = content(src)
        if os.path.exists(dst) and open(dst, 'rb').read() == data: continue
        changes.append(('new' if not os.path.exists(dst) else 'updated', rel))
        if not a.dry:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, 'wb').write(data)

    g = os.path.join(ws, 'glyph_table.tsv')
    if os.path.exists(g):
        n = merge_glyphs(g, os.path.join(ROOT, 'tools', 'glyph_table.tsv'), a.dry)
        if n: changes.append(('updated', 'tools/glyph_table.tsv (%d glyphs)' % n))

    # tools in the repo that the workspace no longer has (deleted or renamed there): report, don't delete
    have = {rel for _, rel in pairs(ws)}
    for f in sorted(glob.glob(os.path.join(ROOT, 'tools', '*.py'))):
        rel = os.path.relpath(f, ROOT)
        if rel not in have and os.path.basename(f) != 'sync_workspace.py':
            changes.append(('only in repo', rel))

    for kind, rel in changes: print('%-13s %s' % (kind, rel))
    if not changes: print('Already up to date.')

    s, v = (newest(ws, f) for f in ('script.tsv', 'voice.tsv'))
    print('sheets from: %s, %s' % (os.path.relpath(s, ws), os.path.relpath(v, ws)))
    print('script.tsv: %d of %d lines in English' % translated(s, 'english'))
    print('voice.tsv:  %d of %d subtitles with their own English (the rest use the script line)' % translated(v, 'english'))


if __name__ == '__main__':
    main()
