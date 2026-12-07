"""Adapt generate_atlas.py output to the stock LVGL glyph record ABI for a RAM-only test."""
import ctypes
import re
import struct


def font_resource(atlas, address):
    header, ink = atlas.read_text().split("static const uint8_t ink[] = {")
    rows = [tuple(map(int, match.split(","))) for match in re.findall(r"\{([0-9, -]+)\}", header)]
    pixels = bytes(map(int, re.findall(r"\d+", ink)))
    if not rows or not pixels or [r[0] for r in rows] != sorted(set(r[0] for r in rows)):
        raise ValueError("Expected sorted unique glyphs from generate_atlas.py")
    records = bytearray(16)
    maps = bytearray()
    for index, (cp, offset, left, top, width, height, advance) in enumerate(rows, 1):
        if offset + ((width + 1) // 2) * height > len(pixels):
            raise ValueError("Bitmap exceeds atlas")
        records.extend(struct.pack("<IHHHHhh", offset, advance * 16, 0, width, height, left, -top-height))
        maps.extend(struct.pack("<IHHIIHBx", cp, 1, index, 0, 0, 0, 2))
    if len(rows) >= 512:
        raise ValueError("Too many character maps")
    glyph_ptr = address + 20
    map_ptr = glyph_ptr + len(records)
    pixels_ptr = map_ptr + len(maps)
    return struct.pack("<4I2H", pixels_ptr, glyph_ptr, map_ptr, 0, 0, (4 << 9) | len(rows)) + records + maps + pixels


def shape_text(library, text):
    layout = ctypes.CDLL(str(library.resolve())).arabic_layout
    layout.argtypes = [ctypes.c_char_p, ctypes.c_uint, ctypes.POINTER(ctypes.c_uint16), ctypes.c_uint]
    output = (ctypes.c_uint16 * 64)()
    encoded = text.encode()
    count = layout(encoded, len(encoded), output, len(output))
    if count < 0:
        raise ValueError("Text exceeds fixture layout coverage")
    return "".join(chr(cp) for cp in output[:count])
