# Vol 1 longer names: findings (port of Vol 3 longer-names branch, docs/longer-names.md)

- Debug emulator: /home/user/yabsrc/yabause-0.9.15/build/src/qt/yabause-qt (apt source + src/dbgwatch.c hooks).
  Commands via /tmp/yabcmd (watch LO HI / unwatch / pcs LO HI / nopcs / dump ADDR LEN FILE / poke ADDR HEX), log /tmp/yablog.
  Driver: /home/user/emu/drive2.py with YAB=... env; script cmd "c <command>", "aim X Y" moves the hand.
  Name entry: from title "k Return, k z" -> name screen; "aim 298 225" + z = かな(ABC) tab; letters grid row y 268/293/318, x 150 + 32*col.
  Return = next field (auto-fills a random kanji name if empty), Return = confirm screen, Return = start.
- Vol 1 overlays (SUBS1, DISPLAY) load at 0x06035540 (Vol 3: 0x06038340).
- Name struct identical to Vol 3: +8 = 0x14c surname block, +12 = 0x1bc given block, SJIS fields +16/+24 (8 bytes), tab image +0x20.
  Seen at 0x060682f0 (high) and copies in low WRAM (0x248260.., 0x2611f8..).
- DISPLAY.BIN builder (same code as Vol 3 0x0603b2c8): Vol 1 at file offset 0x2e38 = 0x06038378.
  Literals: resource fn 0x0600a38c (Vol3 0x0600a804), string slots 0x0604b4a8/0x0604b4ac, glyph ptr slots 0x0604d26c/0x0604d270,
  string buffers 0x06038308 / 0x0603830f.
- Name entry (SUBS1) is a different program from Vol 3 (only ~18% shared 16-byte chunks).
  Entry buffer for the current field: low WRAM 0x0024a240 (SJIS, 3 chars, 81 40 padded, NUL at +6).
  Typing writes via lib 0x0601d3e4/0x0601d3f4 (strcpy-like) called from SUBS1 0x0603e87a (function starts 0x0603e826).
  Vol 3 render-glyph-block routine (0x0603d374) exists in Vol 1 SUBS1 at offset 0x17e1c = 0x0604d35c.

## Name entry (SUBS1, Vol 1) mapped so far
- Global ctx pointer at [0x0605e144]. ctx+108 = cursor 0..6 across both names (0-2 surname, 3-5 given, 6 = full).
  ctx+100 / ctx+104 = surname / given field objects (r4 to textset), ctx+92 / ctx+96 = their text objects
  (text buffer at +0x154, e.g. 0x0024a0ec+0x154 = 0x0024a240; max bytes at +0x178).
  ctx+112 = tab image, ctx+116 / ctx+120 = surname / given glyph blocks, ctx+0x80 = struct+16 (SJIS fields).
- textset 0x0603e818(r4 obj, r5 textobj, r6 pos, r7 len, [sp] = SJIS char ptr): copies into textobj+0x154+2*pos, re-renders (0x06037e28).
- Insert: in the big input routine, code at 0x0604062a..0x060406b8 (cursor<=2 -> surname, <=5 -> given at pos-3, then cursor++ ; >5 -> 6).
  Same pattern again at 0x06040718.. (second input path). Delete path not traced yet (x button animates the last char).
- Confirm 0x0603e678(r4 surname SJIS, r5 given SJIS): 0x0603e414 = char count; clears tab 0x0603e348(tab,40,15),
  frame 0x0603e37c(tab,40,15), draws SURNAME on the tab 0x0603e470(r4 sjis, r5 tab), renders glyph blocks
  0x0603e594(sjis, block) (count u32 + 36-byte glyphs via 0x06038dd4), then copies 7 bytes+NUL of each name to struct+16 / +24.
- ctx (= [0x0605e144]) was 0x0024b660 in runs; cursor = ctx+108 = 0x0024b6cc.
- Insert sites: 0x06040694 (jsr 0x0603e818 via pool 0x060407fc, r7=1, [sp]=char ptr) then cursor++ at 0x060406a6;
  second site 0x06040748 (pool 0x060407fc too). Pool 0x060407fc also used by the init loop at 0x060406c2 (r7=16).
- Delete (x): 0x060407c6: if cursor>0 cursor--; then jsr 0x0603de58(r4=1) (sound) via pool 0x06040824. It does NOT clear the char;
  the pencil just moves back and the next insert overwrites.
- DISPLAY patch ported (tools/names/disp_names.s + apply_names.py in /home/user/vol1-en/tools/names) and TESTED:
  poking blocks (count, 0xA54E4D21, ASCII) at struct 0x00248264+0x14c / +0x1bc after confirm shows the long names in dialogue.
- Debug emulator log: /tmp/yablog is reopened on each command batch; truncate it with ': >' rather than rm.
- Field text render 0x06037e28(r4 textobj, r5 text) -> 0x06038f48: VRAM = 0x25c75020 + textobj[0x17c]*0x600,
  sprite 48x12 4bpp (24 bytes/row, 288 bytes), glyph cells 16 px, colours 1..3. Pools: 0x0603e7d8, 0x0603e8cc (inside textset), 0x0603e91c.
- Confirm 0x0603e678 is called through pool 0x06042e64. textset pools: 0x0603ff18, 0x060407fc. Sound 0x0603de58 pool for delete: 0x06040824.
- NOT FREE: 0x0605e5d4..0x0605ed40 is heap (memset twice by 0601c30e at load, then used). The file's zero tail (0x060561fc..0x0605e5d4) is BSS.
- Plan: store the patch code in the file's zero tail; SUBS1's entry literal (0x06035554 -> 0x06035808 main) points to a stub that copies
  the code to low WRAM (0x209028..0x24324e is zero in every dump: title, name entry, dialogue), re-zeroes the tail, restores the literal, jumps to main.
- Typing: textset 0x0603e818(r4 fieldobj, r5 textobj, r6 pos, r7 nchars, [sp] src SJIS bytes hi,lo); buffer textobj+0x154; memcmp/memcpy then render.
  Insert sites call it with r7=1 then do cursor++ themselves; the init loop (state 6) calls it with r7=16 via the same pool 0x060407fc.

## Done (beta 3, 2026-12-14)
- tools/names/subs1_names.s: hooks textset pool 0x060407fc, render pools 0x0603e7d8/0x0603e8cc/0x0603e91c, delete sound pool 0x06040824, confirm pool 0x06042e64.
- The main program calls SUBS1/SUBS1S main directly (0x06035808 / 0x0603575c; SUBS1S is the one used at new game). Main's first 12 bytes jump to the loader in the BSS tail (0x06056200), which copies the code to low WRAM 0x0023c000, zeroes the tail, restores main.
- 0x0601be78 is a cache purge (writes to 0x4xxxxxxx): the debugger logs it as writes of 0; not real.
- CONFIRM returns -2/-1 for empty surname/given (the caller then picks a random name): the wrapper must keep r0.
- wrap.NAME_PX = 64. Tested: "Takami Kimihito" typed, delete, confirm, dialogue + tab; empty names -> random Japanese name.
- beta 3 image md5 dde8163dd72bb41dec90e1fe93e75866.

## v0.9.1 (2026-12-21): English name order
- First (left) box = given name, second = surname. my_confirm swaps the boxes before the game's CONFIRM, checks the first box itself
  (COUNT 0x0603e414 -> -2 if empty), maps the game's -2 (its "surname" = second box) to -1, and writes asc[0] -> given block +0x1bc,
  asc[12] -> surname block +0x14c; the tab shows the given name first.
- The caller (0x06042d58..) fills an empty first box from the surname list (0x060410cd, 237 x 8 bytes) and an empty second box from
  the given-name list (0x06041849, 194 x 8): apply_names.swap_random_names swaps the list contents.
- NO! on the confirm screen goes back with both boxes kept. Tested: typed names, random names, NO!, dialogue "My name is Kimihito Takami."

## Backup-RAM messages (tools/ramtext.py)
- In ITP.BIN / OPEN.BIN / MENU.BIN (all load at 0x06053530), game text codes with raw ASCII allowed; punctuation has the 0x40 flag.
- The game wraps at 30 characters mid-word; a 0x0a byte is a newline. The 本体RAM / カートリッジRAM pointer table follows the
  カートリッジRAM string; "System RAM" is placed after the album message and both device tables re-pointed.
- Yabause shows the menu with a RAM cart: add `Cartridge\Type=2` and `Cartridge\Path=...` to ~/.config/yabause/qt/yabause.ini.

## v0.9.2

- Pencil marker: `my_pencil` (subs1_names.s) runs before the sprite draw (0x0603d4d0, called through pool 0x06040cec). For the active slot it sets the pencil's x to the box start (94 or 150) + 6 per letter + PEN_DX (default 1).
- Saki's nickname: the DISPLAY nickname table at 0x0604b480 now points at ASCII "Nijino", "Nijino-san", "Saki", "Saki-chan", stored after the name tables. `#虹野さん#` stays a variable in the English script, so the line follows the nickname the player picked. Tested by poking index 0x0604b4b4: "Nijino-san" became "Saki-chan".
- Mio has no nickname variable in this game; `#如月さん#` appears in one line and is written out as "Kisaragi-san".
- Voice clips: bytes below 0x80 in a voice subtitle are one-byte ASCII (half-width spaces). vox.py read them as half of a 2-byte code, so 12 clips looked damaged. All 12 now have English (ids 5138 and 5139 are new rows).
- Ending movie: "The End" shows in English (checked by playing MV000002 in place of the opening).
