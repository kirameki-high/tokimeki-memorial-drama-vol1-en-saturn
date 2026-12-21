# Vol 1 movies: on-screen text (investigation, 2026-12-14)

Files (NAUTS/MOVIE): all AVI containers, video = Duck TrueMotion 1 (rgb555), audio = IMA ADPCM (DK3).
- MV000001.MOV  288x144, 29.97 fps, 1:12  game opening: "1997年 春", 10 cast credits (character + voice actress),
  theme song credit, title 虹色の青春. All Japanese text.
- MV000002.MOV  288x144, 29.97 fps, 0:13  ending: 完 ("The End") at the end.
- TKOPEN.AVI    288x200, 24 fps, 1:22     series intro; only the Tokimeki Memorial Drama Series logo + (c) line. Keep.
- KONAMI.AVI    288x216, 15 fps, 0:11     Konami logo. Keep.

The text is burned into the video frames (ffmpeg decodes it as part of the picture). It is not a separate layer.

TrueMotion 1 has keyframes and inter frames (inter frames skip unchanged blocks): MV000001 has 105 keyframes in 2171 frames
(about one every 0.7 s), MV000002 has 5 in 406. A keyframe is ~7.8 KB, an unchanged frame 15 bytes.

Option A, re-encode (recommended): decode with ffmpeg, draw English text over the Japanese (same spots, same style),
re-encode only the affected stretches, from the first text frame to the next original keyframe, so the untouched frames
after it still decode correctly. Needs a TrueMotion 1 encoder: none exists in ffmpeg or elsewhere that I know of, but the format
is documented by ffmpeg's decoder (truemotion1.c), so a keyframe-only encoder in Python is a moderate job. Rebuild the AVI
index, then move the file to the end of the disc with relocate.py if it grows. Bitrate check: all-keyframe stretches at
30 fps are ~240 KB/s video + 33 KB/s audio, under the Saturn's 300 KB/s CD rate, so they should stream. Test in Yabause and on real hardware.

Option B, overlay: hook the game's movie player and draw English captions as VDP1 sprites at given frame numbers. The
Japanese stays underneath, so each caption needs an opaque or half-transparent box over it. It needs the player's code
and frame counter found first. More fragile, looks worse on these credits over artwork.

## Opening (MV000001.MOV): every piece of on-screen text, checked at 2 frames a second
| Time | Text | Where | English |
|---|---|---|---|
| 0:00.5–0:05 | 1997年　春 | centre, fades over the school gate | Spring 1997 |
| 0:03.5–0:08.5 | 私立きらめき高等学校 (small sign on the gate) | background art | Kirameki High School (optional) |
| 0:05–0:08.5 | 虹野沙希 / 菅原祥子 | lower right | Saki Nijino / Sachiko Sugawara |
| 0:11–0:14 | 私立きらめき高等学校 (big sign) | background art, right | Kirameki High School (optional) |
| 0:11–0:14 | 秋穂みのり / 丹下　桜 | lower left | Minori Akiho / Sakura Tange |
| 0:16.5–0:19.5 | 早乙女好雄 / 上田祐司 | lower right | Yoshio Saotome / Yuji Ueda |
| 0:22–0:25.5 | 如月未緒 / 関根明子 | lower left | Mio Kisaragi / Akiko Sekine |
| 0:22–0:25.5 | 藤崎詩織 / 金月真美 | lower right | Shiori Fujisaki / Mami Kingetsu |
| 0:27.5–0:31 | 紐緒結奈 / 中　友子 | lower left | Yuina Himoo / Tomoko Naka |
| 0:27.5–0:31 | 伊集院レイ / 津野田なるみ | lower right | Rei Ijuin / Narumi Tsunoda |
| 0:33–0:36.5 | 早乙女優美 / よしきくりん | lower left | Yumi Saotome / Kurin Yoshiki |
| 0:33–0:36.5 | 鏡　魅羅 / 五十嵐　麗 | lower right | Mira Kagami / Rei Igarashi |
| 0:27.5–0:31 | small red poster on the stair window (unreadable at this size) | background art | leave |
| 0:39–0:42 | 栗林みえ / 栗林みえ / (特別出演) | lower centre | Mie Kuribayashi / Mie Kuribayashi / (special guest) |
| 0:42.5–0:47.5 | 主題歌 /「出会えて良かった」/ 虹野沙希 | lower right | Theme song / "Deaete Yokatta" (So Glad I Met You) / Saki Nijino |
| 0:42.5–0:46 | きらめき (on the team shirts) | background art | leave |
| 1:05–1:12 | 虹色の青春 | centre, large | Nijiiro no Seishun (or an English title) |
Nothing else: 0:26–0:27, 0:31–0:32.5, 0:37–0:38.5, 0:48–1:05 (Takami, sky, the field) have no text.
Ending (MV000002.MOV): 完 at 0:11–0:13.5, lower left -> "The End".

## Proof of concept (2026-12-15): "Spring 1997" done and working in Yabause
- Wrote a TrueMotion 1 codec (tools/movie/tm1.c): the decoder matches ffmpeg exactly on 400 frames. The encoder does
  compression 8 (2x2 chroma, deltaset 0, vector table 1), packs codewords optimally (DP) and handles escapes and the
  decoder's exact packed arithmetic. Keyframe quality ~40 dB at the original size.
- poc.py: decodes frames 0..263, removes the Japanese card (alpha estimate per frame from the mask at frame 60,
  inverse blend + inpaint), draws "Spring 1997" (URW Z003 italic) with the same fade, re-encodes frames 8..263 (NOP frames
  kept, keyframes stay keyframes, each frame's original header kept), and rebuilds the AVI index. The stream returns to
  the original at keyframe 264, so the rest of the movie is untouched (checked: identical after 264).
- The new file is smaller than the original (12,533,810 vs 12,568,330 bytes), so it is written in place; no relocation.
- Known flaw: a faint ghost of 年 and 春 during the fade-out over the bright school (frames ~140-180). Fix with a better
  clean plate (neighbouring text-free frames) when doing the real thing.

## Done in beta 7 (2026-12-15): all on-screen movie text in English
- tools/movie/movies.py has every card (Spring 1997, 10 cast credits, theme song, title, The End): boxes, frame windows,
  English lines and fonts (Z003 italic for Spring 1997 and The End, Inter for the credits, P052 for the title).
- Removal: Japanese text pixels are found per card (static near-white pixels over the card's steady frames; dark for the
  title) and inpainted; Spring 1997 uses a clean plate tracked back from frame 190 (slow zoom), which removes the ghost.
- The fade of each card is measured per frame from the original and reused for the English (with a light dark edge).
- Decoder now handles compression 4 and 6 too (whole-movie match with ffmpeg). Re-encoded frames use compression 8.
- MV000001: 616 frames re-encoded, 11,744,932 bytes (smaller than the original). MV000002: 1,073,020 bytes (fits).
  Both are written in place by tools/movie_text.py, called from build_disc.py; results cached in ~/.cache.
- Checked: ffmpeg decodes both cleanly; the opening plays in Yabause with the English credits and the game continues.
  The ending was not reached in the emulator (it needs a full playthrough), only checked with ffmpeg.
- Song title rendered as "So Glad I Met You" (出会えて良かった); the title as "Nijiiro no Seishun". Easy to change in CARDS.

## Beta 8 (2026-12-15): date cards in English
- The date card at the start of a scene ("4月18日（金） / 放課後") is not drawn from a font: each scene XDT in DATA.DPK
  carries it as a small pre-drawn picture chunk (86-88 x 29-31, at 3-4,4), backdrop included. Found by watching
  VDP1 VRAM writes: DISPLAY.BIN's XDT picture decoder (0x0604A7A0, same codec as tools/xdtimg.py) writes it.
- tools/datecards.py: 40 cards in 10 files (S0103 S010E S0129 S012A S0132 S0140 S0162 S0181 S0193 S0213).
  Japanese painted out (neighbour fill), English drawn in Nimbus Sans Narrow Bold ("Fri, Apr 18" / "After School").
  Places: 放課後 After School, 昼休み Lunch Break, 自宅 Home, 駅前 Station, 遊園地 Amusement Park,
  スポーツセンター Sports Center, 対校試合 School Match; 同じ日の = "Same Day". Weekdays computed for 1997.
- S0140 needs slightly coarser colours inside the card to fit its DPK slot (automatic fallback).
- build_disc.py runs it after gfx1. Checked in Yabause: the first scene shows "Fri, Apr 18 / After School".
- movies.py alpha fix (max with median, skip < 0.02) is in; the remaining differences on the darkest fade frames are
  at most 3/31 levels.
- Beta 8 Track 1 MD5 47285f3fc8e68c6f8d86b740d82dec11; xdelta MD5 3e56421feba9b3b8c546de512de24d00.

## Beta 9 (2026-12-17)
- Name-entry tab buttons: SHOTPAC.DPK/NENTCH1S.PAC holds them uncompressed (16-colour table, 0x20 bytes LE, then 48x24 4bpp
  pixels; 8 sprites from 0x840, 0x260 apart: かな, 漢字, カナ, 記号 each normal + selected). tools/nametabs1.py relabels them
  ABC / Kanji / Kana / Sym (called from gfx1.apply). Found by matching VDP1 VRAM from the name screen against disc files.
- Title screen version stamp from translations/VERSION ("English beta 9"), drawn into IMAGES.DPK/NTITLE.RGB.
- Track 1 MD5 c77ea01ccad3fbb5d51d609a0baea5f0; xdelta MD5 8506935ec1ee6cb19ad3be3606d6729b.
- CHD (chdman createcd, verified): b1a722e07172bac8bd605c37399bca50, 436,678,190 bytes.
