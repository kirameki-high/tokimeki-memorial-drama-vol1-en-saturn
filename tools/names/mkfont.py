"""usage: mkfont.py FONTS_DIR 6x10.pil
Pre-render the two small proportional fonts used by the name-entry patch.
Format: u8 height, 3 pad, then 95 x (u16 offset from font start, u8 advance, u8 0) for ASCII 0x20-0x7E,
then per glyph height x advance bytes, one byte per pixel, level 0-15."""
import sys
from PIL import Image, ImageDraw, ImageFont
def build(ttf, size, H, cap_top):
    f = ImageFont.truetype(ttf, size)
    top = f.getbbox('A')[1]
    hdr = bytearray([H, 0, 0, 0]); data = bytearray(); tab = bytearray()
    base = 4 + 95 * 4
    for c in range(0x20, 0x7f):
        ch = chr(c); adv = max(1, round(f.getlength(ch)))
        im = Image.new('L', (adv + 4, H), 0)
        ImageDraw.Draw(im).text((0, cap_top - top), ch, fill=255, font=f)
        px = im.load()
        off = base + len(data)
        tab += bytes([off >> 8, off & 255, adv, 0])
        for y in range(H):
            data += bytes(min(15, (px[x, y] + 8) // 17) for x in range(adv))
    return bytes(hdr + tab + data)
def build_pixel(pil_font, H, top):
    """1-bit pixel font (X11 misc-fixed 6x13) drawn like the game's kanji: white strokes (level 15)
    with a dark drop shadow (level 4) one pixel right and down. Levels >> 2 give the 2bpp field colours."""
    f = ImageFont.load(pil_font)
    hdr = bytearray([H, 0, 0, 0]); data = bytearray(); tab = bytearray()
    base = 4 + 95 * 4
    for c in range(0x20, 0x7f):
        adv = 6
        im = Image.new('L', (adv + 2, H + 2), 0)
        ImageDraw.Draw(im).text((0, top), chr(c), fill=255, font=f)
        px = im.load()
        off = base + len(data)
        tab += bytes([off >> 8, off & 255, adv, 0])
        for y in range(H):
            for x in range(adv):
                ink = px[x, y] > 127
                sh = x > 0 and y > 0 and px[x - 1, y - 1] > 127
                data.append(15 if ink else 4 if sh else 0)
    return bytes(hdr + tab + data)

if __name__ == '__main__':
    fd = sys.argv[1]
    # field font: misc-fixed 6x13 (public domain X11 font; converted to PIL format with PcfFontFile)
    open('field.fnt', 'wb').write(build_pixel(sys.argv[2], 13, -1))
    open('tab.fnt', 'wb').write(build(fd + '/LiberationSans-Regular.ttf', 9, 13, 3))
