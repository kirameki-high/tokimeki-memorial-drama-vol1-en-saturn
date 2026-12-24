Notes and tools for the Nijiiro no Seishun translation.

- `translating.md`: how to edit the translation, rebuild the disc and make a release, plus the general style rules
  (carried over from Vol. 3; see the note at its top). **Translators: start here.**
- `notes/01-disc-analysis.md`: the Vol. 1 disc, its files, script, text encoding and font, and how it differs from Vol. 3.
- `notes/movies.md`: the on-screen text in the movies and how the English versions are made.
- `notes/longer-names.md`: research notes for the 8-letter player names (name entry and dialogue code addresses).

Tools (`../tools/`, pure Python plus numpy and Pillow; shared with the Vol. 3 project, where the full engine notes live):

| Tool | What it does |
|---|---|
| `build_disc.py <original.bin> <English.bin> [--tl DIR]` | Builds the English Track 1 from the original one; `../patch.py` runs it |
| `extract_script.py <disc.bin> [-o work]` | Dumps every script line and voice-clip subtitle into empty translation sheets |
| `lint_built.py <original.bin> <English.bin> <out.tsv>` | Checks every English line as the game will show it: leftover Japanese, unknown codes, lines too wide |
| `make_xdelta.py <orig> <English>` | xdelta patch and `checksums.txt` for a release (needs `xdelta3`) |
| `export_english.py OUT.txt [LABEL]` | The English script as one plain-text file for proofreading |
| `sync_workspace.py <workspace>` | Updates this repository from the translation workspace (see the main README) |
| `iso.py`, `cdsector.py` | ISO 9660 listing, sector reads, writes with EDC/ECC (MODE1/2352 images) |
| `relocate.py` | Moves a file to the end of the data track and repoints the directory record |
| `dpk.py`, `dpkpatch.py` | DIRF `.DPK` archives: read/write, and in-place replacement on a disc image |
| `sz.py` | The `GAMExx.SZ` script container (bytecode + string table) |
| `textcodec.py`, `jpenc.py`, `glyph_table.tsv` | Game text codes ↔ characters (the 1,549-glyph Vol. 1 font table) |
| `reinsert.py`, `wrap.py` | Rebuild a script file with English lines: repointing, packing, word wrap and pages |
| `voicemap.py`, `vox.py` | Which script lines own which voice clips; the subtitle text inside `PN_VOX1.PAC` clips |
| `nametabs.py` | Redraws the speaker name tabs (`NAMEID1.DAT`) |
| `gfx1.py`, `nametabs1.py` | Vol. 1 graphics and menu data: Latin letters on the name-entry page, the English name-entry tab buttons, and the version stamp on the title screen (from `translations/VERSION`) |
| `movie_text.py`, `movie/` | English text in the opening and ending movies: card layout and inpainting (`movies.py`), a TrueMotion 1 decoder/encoder (`tm1.c`, compiled on first use; `truemotion1data.h` from FFmpeg, LGPL 2.1+) |
| `datecards.py` | The 40 scene date cards drawn in English |
| `ramtext.py` | The backup-RAM messages in English (save-device menu, memory full, format, album data, Yes/No) |
| `names/` | Player names up to 8 Latin letters (SH-2 patches for name entry and dialogue; see its README) |
| `sh2dis.py` | A small SH-2 disassembler used for research |
| `gfx_en.py`, `xdtimg.py`, `articles.py`, `draw_articles.py`, `articles_dpk.py` | Vol. 3 graphics and proofreading-minigame tools, kept for reference; the Vol. 1 build doesn't use them |
| `fonts/` | Liberation and DejaVu fonts (free licences, see the LICENSE files), bundled so every build is identical |
