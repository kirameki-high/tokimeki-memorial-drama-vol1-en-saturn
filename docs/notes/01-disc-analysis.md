# 01 Disc analysis: Tokimeki Memorial Drama Series Vol. 1 (Nijiiro no Seishun)

## The disc is the Sega Saturn release, not PS1
- Track 1 header: `SEGA SEGASATURN`, product **T-9522G**, V1.000, 1997-05-23, CD-1/1, title "NIJIIRO NO SEISYUN".
- One disc. Track 1 MODE1/2352 data, 662,384,352 bytes, MD5 `3972d2df8377f99ecddcfb5f9c4f994a`. Track 2 audio, 1,060,752 bytes.
- So the Vol. 3 Saturn pipeline applies almost unchanged.

## Filesystem (path, LBA, size)
| File | Size | What it is |
|---|---|---|
| AIPL.BIN, BOOT.BIN | 37 KB, 202 KB | Boot |
| NAUTS/KERNEL.SC | 892 B | Boot script (same NAUTS engine as Vol. 3) |
| NAUTS/PROG.DPK | 1.1 MB | 16 SH-2 programs (DISPLAY, ITP, MENU, OPEN, ROLL, SUBS1-4, MV, ...) |
| NAUTS/GAME1.DPK | 1.6 MB | **35 GAMExx.SZ scene scripts (GAME00-GAME22) + NAMEID1.DAT** |
| NAUTS/FONT.DPK | 123 KB | KPRFONT.MDB, KPRFONT.RB, RUBI.DAT |
| NAUTS/DATA.DPK | 33 MB | 227 Sxxxx.XDT scene files + DATATBL |
| NAUTS/IMAGES.DPK | 1.9 MB | Title, START, TELOP, TRUE, PHOTO1-18, ROLL.PAK (credits) |
| NAUTS/PAK.DPK | 2.0 MB | 30 animation packs (PNMENU, SELECT, ALBUM, END, ...) |
| NAUTS/SHOTPAC.DPK | 4.6 MB | Event packs + DIC*.TXT, KANJIFN2.RB |
| NAUTS/DEV.DPK | 6 KB | NOPAC1/2.TBL |
| NAUTS/PN_VOX1.PAC | 334 MB | 5,626 voice clips, every one with a subtitle header |
| NAUTS/PN_BGM1.PAC, PN_SE1.PAC | 157 MB, 3.8 MB | Music, sound effects |
| NAUTS/MOVIE/ | 37 MB | KONAMI.AVI, TKOPEN.AVI, MV000001/2.MOV |
| NIJI_ABS/BIB/CPY.TXT | | Saturn abstract/biblio/copyright (Shift-JIS) |

All 8 DPK archives unpack with Vol. 3 `dpk.py`; every entry's CRC-32/BZIP2 checksum verifies, so `dpkpatch.py` applies as is.

## Script (GAME1.DPK/GAMExx.SZ)
- Same container as Vol. 3 (`sz.py` parses all 35 files): code + NUL-separated string table + 4-byte trailer.
- 30,206 strings in total. Largest file GAME02.SZ, 84 KB (Vol. 3 load limit was about 102 KB, so there is headroom but not much).
- Vol. 3's text command pattern `c0 6a|6b|6e e3 <u16 speaker> <u16 W>` matches: every pointer found lands exactly on a string start (30,732 text commands). So `reinsert.py` pointer rewriting should work. GAME00 (menus/system) and GAME22 (2,118 short strings, probably choices or lists) use other commands and need a look.

## Text encoding
- Same scheme as Vol. 3 (`textcodec.py`): 7Fxx hiragana, 7Exx katakana, 6Axx-70xx kanji/symbols, bit 14 clear = same glyph with a flag. Kana decode correctly with the Vol. 3 codec (checked on GAME05).
- Voice subtitles use the Vol. 3 voice encoding (81xx/82xx/9xxx); `vox.py` parses all 5,626 headers (6,367 subtitle pages).

## Font: the one real difference
- KPRFONT.MDB: header u32 0x188 (96-entry proportional font for Latin/digits), u32 0x9DA = start of the main font.
- Main font: **1,549 glyphs**, 12x12, 2bpp, 36 bytes each (Vol. 3 had 1,909). Kana order 0-168 is identical to Vol. 3.
- The kanji (169+) are drawn differently and in a different order: none match Vol. 3's bitmaps pixel for pixel. So Vol. 3's `glyph_table.tsv` cannot be reused directly; a new Vol. 1 glyph table is needed (automatic image matching, then review in sentence context, as in Vol. 3).

## Existing work
- No English patch for Vol. 1 found (web search, Dec 2026). Craig's Vol. 2 analysis notes say Vol. 2 uses the same engine too.

## Update: kanji table, script sheet, pilot build (Dec 9)
- Kanji table: all 1,380 kanji glyphs (169-1548) read from rendered sheets, then about 600 corrected in sentence context. `glyph_table.tsv`. Random samples of 200 lines now read cleanly; a handful of rare glyphs may still be wrong.
- Name tabs: NAMEID1.DAT holds 28 tiles (same 40x15 4bpp format as Vol. 3). Tile 0 is 村田 (the default player surname), 1 Saki, 2 Minori, 3 Mio, 4 Shiori, 5 Saotome (Yumi), 6 Mira, 7 Yuina, 8 Yoshio, 9 Coach, 24 Kuribayashi (Mie). `names.tsv`.
- Variables: `#虹野さん#` (497 lines) = what the player calls Saki; `#俺#` (135) = the player's chosen pronoun (English uses I/me/my); `#高見#`/`#公人#` = player name.
- Sheet: 27,858 text lines, 13,407 unique; 4,878 unique voice subtitles. 324 voice references point at sectors that are not clip headers (to check).
- Pilot: GAME13 (sports shop) translated and built with the Vol. 3 builder (patched copy, pointers and DPK checksums verified). Patch: `patch/Nijiiro_no_Seishun_EN_pilot.xdelta` against Track 1 MD5 3972d2df8377f99ecddcfb5f9c4f994a.
- Not verified yet: line wrapping and box size in game. Yabause 0.9.15 here boots the disc to the title screen but ignores pad input, so the in-game check needs Craig's emulator (Mednafen/Kronos) or another fix.
