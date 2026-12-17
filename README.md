# Tokimeki Memorial Drama Series Vol. 1: Nijiiro no Seishun — Sega Saturn English patch

Patches the Japanese Sega Saturn version of *Tokimeki Memorial Drama Series Vol. 1: Nijiiro no Seishun*
(ときめきメモリアル ドラマシリーズ Vol.1 虹色の青春, Konami, 1997, one disc) into English. The game's own
engine draws the English: the patch rewrites every scene's text, the subtitles of the voiced lines and the
speaker name tabs, puts English text into the opening and ending movies and the date cards, adds Latin letters to name entry, and allows player names of up to 8 letters.

**Beta 8.** The whole script is translated (13,407 unique lines), the voiced lines included, and has had a
proofreading pass; the opening and ending movies and the scene date cards are in English. But the game hasn't been played through from start to finish yet: see [Known issues](#known-issues).
The translation is made with Claude (Anthropic), scene by scene, following the glossary and style guide of
the [Vol. 3 patch](https://github.com/kirameki-high/tokimeki-memorial-drama-vol3-en), and edited by Craig.
The tools are the Vol. 3 tools, adapted to Vol. 1, written with Claude.

## Disclaimer

This is an unofficial fan project, not affiliated with, endorsed by or sponsored by Konami.
*Tokimeki Memorial* and all related names, characters and artwork are trademarks and copyrights of
Konami Digital Entertainment.

This repository contains no disc images, BIOS files or game files: you need your own copy of the game.
The translation files carry the Japanese text next to the English, for translators to work from. The
patcher only writes a new copy of your disc image and never changes the original. Don't distribute
patched images.

## Which disc you need

*Nijiiro no Seishun* for Sega Saturn, Japan (T-9522G), as a BIN/CUE image: one `.cue` with Track 1 (data)
and Track 2 (audio) as separate `.bin` files. Only Track 1 changes:

| Original Track 1 | Size (bytes) | MD5 |
|---|---|---|
| T-9522G | 662,384,352 | `3972d2df8377f99ecddcfb5f9c4f994a` |

The beta 8 patch turns it into a Track 1 with MD5 `47285f3fc8e68c6f8d86b740d82dec11`. The beta 6 xdelta
on the Releases page turns it into `de327c14e52740ccfd611b28b8823b16`.

## Quick install: xdelta patch

1. **Download the patch** from the
   [Releases](https://github.com/kirameki-high/tokimeki-memorial-drama-vol1-en-saturn/releases) page.
   The newest one there is **beta 6** (`Nijiiro_no_Seishun_EN_beta6.xdelta`): it has the whole translated
   script, but the movies, the title and menu graphics and the date cards are still in Japanese. Beta 7 and
   beta 8 aren't on Releases yet; to get beta 8, build it with the Python patcher below.
2. **Check your disc:** the MD5 of `(Track 1).bin` must match the table above. If it doesn't, use the Python
   patcher below instead.
3. **Apply the patch to `(Track 1).bin`** with any xdelta tool:
   [Delta Patcher](https://github.com/marco-calautti/DeltaPatcher) on Windows, macOS or Linux, or
   `xdelta3 -d -s "original (Track 1).bin" patch.xdelta "English (Track 1).bin"`.
4. **Keep the file name.** Put the patched Track 1 in a new folder under **the same name as the original**,
   and copy the original `.cue` and `(Track 2).bin` next to it: the `.cue` then works as it is.

The patched Track 1 is bigger than the original; that's expected (the English script is added after the end
of the data track).

## How to patch the game with Python

For translators, for testing changes to `translations/`, or if your disc doesn't match the checksum.

1. **Install Python 3.10 or newer** ([python.org](https://www.python.org/downloads/); on Windows tick
   **"Add python.exe to PATH"** in the installer).
2. **Download this project** (**Code → Download ZIP**, or `git clone`) and open a terminal in its folder.
3. **Install the packages the patcher uses** (once): `python -m pip install -r requirements.txt`
   (on Windows you can use `py` wherever this README says `python`; on macOS and Linux, `python3`).
   The English movie text also needs a C compiler on the PATH as `gcc` (on macOS, the Xcode command line
   tools; on Linux, `gcc`). Without one the patcher still works and leaves the movies in Japanese. The movie
   step takes several minutes the first time and is cached afterwards.
4. **Run the patcher** on the folder that holds your disc, or on its `.cue`:

   ```bash
   python patch.py "path/to/your/Nijiiro no Seishun folder"
   ```

5. **Wait for `Done`.** The English disc goes into a new folder next to the original, named after the disc
   with ` [English]` added, holding the `.cue`, the new Track 1 and a copy of Track 2.

| Option | What it does |
|---|---|
| `-o FOLDER` | Write the English disc to `FOLDER` |
| `-f` | Replace an English disc that is already there (re-patching after an update) |
| `--tl DIR` | Use other translation files than `translations/` |

## Playing

- Load the English `.cue` in your emulator (Mednafen/Beetle Saturn, Kronos, Yaba Sanshiro, SSF…) or copy
  the disc to an optical drive emulator.
- **Name entry:** the Latin letters are on the かな page (up to 8 letters for each name).

## Known issues

- **Not played through yet.** Line wrapping and text box fit have been checked in the opening scenes only.
- Two voice clips (0x19677, 0x1c242) are damaged on the original disc, so their subtitles stay in Japanese.
- Choosing a nickname for Saki or Mio doesn't change what the English text calls them.
- With long player names, the pencil marker overlaps the last letters of the name.
- The English in the ending movie was checked frame by frame outside the game, not yet in the emulator.

## Helping improve the translation

Everything a translator edits is in [`translations/`](translations/): `script.tsv` (all story text, one row per
unique Japanese line), `voice.tsv` (voiced-line subtitles) and `names.tsv` (speaker tabs). Edit the `english`
column in a spreadsheet or text editor, rebuild with `patch.py`, and play.
[docs/translating.md](docs/translating.md) explains the columns and the formatting rules.

Report problems (untranslated text, cut-off lines, hangs) with the scene and a screenshot if you can.

## Repository layout

| Path | What it is |
|---|---|
| `patch.py` | Builds the English disc from your original |
| `translations/` | The translation: Japanese and English side by side |
| `tools/` | Disc, archive, script, voice-clip, name-entry and graphics tools that the patcher uses (see [docs/README.md](docs/README.md)) |
| `docs/` | [Translating](docs/translating.md) and research notes on the Vol. 1 disc |

## Keeping the repository in sync with the workspace

The translation is worked on in a separate workspace folder (flat layout: `script.tsv`, `voice.tsv`,
`names.tsv`, `glyph_table.tsv`, `tools/`, `notes/`). To bring this repository up to date from it:

```bash
python tools/sync_workspace.py path/to/vol1 -n   # list what changed
python tools/sync_workspace.py path/to/vol1      # copy it in, then review with git diff and commit
```

It never copies disc images, xdelta or `.secpatch` files, or the working chunks in `tl/` and `vtl/`
(already merged into `script.tsv` and `voice.tsv`). Release patches go on the Releases page, not in git.

## Credits

- **Project lead, translation direction and editing:** Craig
- **Translation and tools:** Claude (Anthropic)
- **Fonts:** Liberation (Red Hat, SIL OFL 1.1), DejaVu, X11 misc-fixed 6x13 (public domain); for the movie
  text and date cards, Inter (SIL OFL 1.1) and URW base35 Z003, P052 and Nimbus Sans Narrow (AGPL-3.0 with font exception). The licences are in
  `tools/fonts/`.
- **TrueMotion 1 tables:** `tools/movie/truemotion1data.h` is from [FFmpeg](https://ffmpeg.org/)
  (LGPL 2.1 or later; its licence header is kept in the file)
- **Original game:** Konami
