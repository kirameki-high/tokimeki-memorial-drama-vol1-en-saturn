"""Patch user data in a MODE1/2352 .bin image and recompute EDC/ECC.
patch(img_path, iso_offset, data): iso_offset is a byte offset in the 2048-byte user-data space."""

# EDC (CRC32 variant used on CD-ROM)
EDC_TABLE = []
for i in range(256):
    e = i
    for _ in range(8):
        e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
    EDC_TABLE.append(e)


def edc(data):
    e = 0
    for b in data:
        e = (e >> 8) ^ EDC_TABLE[(e ^ b) & 0xff]
    return e


# GF(2^8) tables for ECC
ECC_F = [0] * 256
ECC_B = [0] * 256
for i in range(256):
    j = (i << 1) ^ (0x11D if i & 0x80 else 0)
    ECC_F[i] = j & 0xff
    ECC_B[i ^ (j & 0xff)] = i


def ecc_compute(sector, major_count, minor_count, major_mult, minor_inc, dest):
    size = major_count * minor_count
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        ecc_a = 0
        ecc_b = 0
        for minor in range(minor_count):
            temp = sector[0xC + index]
            index += minor_inc
            if index >= size:
                index -= size
            ecc_a ^= temp
            ecc_b ^= temp
            ecc_a = ECC_F[ecc_a]
        ecc_a = ECC_B[ECC_F[ecc_a] ^ ecc_b]
        sector[dest + major] = ecc_a
        sector[dest + major + major_count] = ecc_a ^ ecc_b


def fix_sector(sec):
    """sec: bytearray(2352) MODE1. Recompute EDC at 0x810 and ECC P/Q."""
    e = edc(sec[0:0x810])
    sec[0x810:0x814] = e.to_bytes(4, 'little')
    sec[0x814:0x81C] = b'\x00' * 8
    ecc_compute(sec, 86, 24, 2, 86, 0x81C)
    ecc_compute(sec, 52, 43, 86, 88, 0x8C8)


def read_sector(f, lba):
    f.seek(lba * 2352)
    return bytearray(f.read(2352))


def patch(img_path, iso_offset, data):
    with open(img_path, 'r+b') as f:
        pos = 0
        while pos < len(data):
            off = iso_offset + pos
            lba, within = divmod(off, 2048)
            n = min(2048 - within, len(data) - pos)
            sec = read_sector(f, lba)
            sec[16 + within:16 + within + n] = data[pos:pos + n]
            fix_sector(sec)
            f.seek(lba * 2352)
            f.write(sec)
            pos += n


def verify(img_path, lba):
    with open(img_path, 'rb') as f:
        sec = read_sector(f, lba)
    orig = bytes(sec)
    fix_sector(sec)
    return bytes(sec) == orig
