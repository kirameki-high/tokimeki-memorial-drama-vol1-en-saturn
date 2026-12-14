# Longer player names

`apply_names.py IMAGE.bin` patches SUBS1.BIN and DISPLAY.BIN inside NAUTS/PROG.DPK (build_disc.py runs it).
Ported from the Vol. 3 patch; see docs/notes/longer-names.md for the Vol. 1 addresses.

The assembled `.bin` files are committed, so a disc build needs no SH-2 toolchain. To change the code:

    ./build.sh            # needs sh4-linux-gnu-as / ld / objcopy (binutils-sh4-linux-gnu)

Fonts: `python3 mkfont.py ../fonts koi6x13.pil` regenerates field.fnt (name boxes; X11 misc-fixed 6x13,
public domain, converted with PIL's PcfFontFile) and tab.fnt (speaker tab; Liberation Sans).
apply_names.py copies the ASCII width table from the disc's KPRFONT.MDB into the code (symbol kprw),
used to keep names within the dialogue budget (wrap.NAME_PX, 64 px).
