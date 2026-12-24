# Tokimeki Memorial Drama Series Vol. 1: Nijiiro no Seishun — Sega Saturn English patch

Patches the Japanese Sega Saturn version of *Tokimeki Memorial Drama Series Vol. 1: Nijiiro no Seishun*
(ときめきメモリアル ドラマシリーズ Vol.1 虹色の青春, Konami, 1997, one disc) into English. The game's own
engine draws the English: the patch rewrites every scene's text, the subtitles of the voiced lines and the
speaker name tabs, puts English text into the opening and ending movies and the date cards, adds Latin letters to name entry, and allows player names of up to 8 letters.

**Version 0.9.3 (beta).** The whole script is translated (13,407 unique lines), the voiced lines included, and has had a
proofreading pass; the opening and ending movies the scene date cards and the name-entry tabs are in English. But the game hasn't been played through from start to finish yet: see [Known issues](#known-issues).
The translation is made with Claude (Anthropic), scene by scene, following the glossary and style guide of
the [Vol. 3 patch](https://github.com/kirameki-high/tokimeki-memorial-drama-vol3-en), and edited by Craig.
The tools are the Vol. 3 tools, adapted to Vol. 1, written with Claude.

## Screenshots

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/screenshots/opening-movie-title.png" alt="Opening movie title card reading Nijiiro no Seishun" width="400"><br>Opening movie</td>
    <td align="center" width="50%"><img src="docs/screenshots/opening-movie-cast.png" alt="Opening movie cast credits for Mio Kisaragi and Shiori Fujisaki" width="400"><br>Cast credits in the opening movie</td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/screenshots/name-entry.png" alt="Name entry screen with Kimihito Takami typed on the ABC tab" width="400"><br>Name entry, with up to 8 letters per name</td>
    <td align="center" width="50%"><img src="docs/screenshots/date-card.png" alt="Soccer field with a date card reading Fri, Apr 18, After School" width="400"><br>Date card</td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/screenshots/dialogue-saki.png" alt="Saki asks: Oh, I get it. You're nervous, right? About the new starting lineup?" width="400"><br>Dialogue</td>
    <td align="center" width="50%"><img src="docs/screenshots/command-menu.png" alt="Command menu over Saki with the options Look and Talk" width="400"><br>Command menu</td>
  </tr>
</table>

Screenshots taken from v0.9.3 in an emulator, using scenes from the start of the game. Game images © Konami.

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

The v0.9.3 patch turns it into a Track 1 of 665,623,056 bytes with MD5 `603fc64c7309b3fcabde4b49f23e39b2`
(CRC32 `780ED4AE`).

## Quick install: xdelta patch

1. **Download the patch** (`Nijiiro_no_Seishun_EN_v0.9.3.xdelta`) from the
   [Releases](https://github.com/kirameki-high/tokimeki-memorial-drama-vol1-en-saturn/releases) page.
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
- **Name entry:** switch to the **ABC** tab to type in English. Enter the first name, then the last name (up to 8
  letters each).
- The nickname you choose for Saki (Nijino-san, Nijino, Saki-chan, Saki) is used in the English text. Mio has no
  nickname choice in this game, so she is always "Kisaragi-san".
- The title screen shows the patch version ("English v0.9.3") in the corner.

## Known issues

- **Not played through yet.** Every line was checked for fit by reading it back from the built disc
  (`tools/lint_built.py`). Using test discs, 13,487 of the 13,584 distinct lines and voice subtitle pages
  (99.3%) have been seen on screen, all matching the script. The other 97 are short words or boxes that the
  text recognition misread. The game hasn't been played from start to finish yet.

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
