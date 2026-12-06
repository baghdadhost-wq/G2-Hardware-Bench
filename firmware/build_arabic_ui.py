"""Add nine fixed Arabic labels to the stock 2.4.0.24 main image."""
import argparse
import hashlib
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

BASE = 0x438000
FONT_DESC = 0x7A8348
STOCK_SHA = "df8cfddf3bd29a8351129a8364a8e0dafb347ffc7bfcbca5b52fdd973a7cce4a"
FONT_SHA = "504d7407d86875acf7d04dfaa0fd7524d0b8797723bc4aa18022f29db25b0b6e"
TESTED_SHA = "62d7b9549f70a9be8f2309ca9885be078a1c5fee36dbe221b38a2680a1bfaef7"
LABELS = [
    ("No news available", "لا توجد أخبار"),
    ("Add new sources in the app", "أضف مصادر من التطبيق"),
    ("Teleprompt", "الملقن"), ("QuickNote", "ملاحظة"),
    ("Silent Mode", "الوضع الصامت"), ("Brightness", "السطوع"),
    ("Translate", "ترجمة"), ("Dashboard", "الرئيسية"), ("New note", "ملاحظة جديدة"),
]
RECORD = struct.Struct("<IHHHHhh")
CMAP = struct.Struct("<IHHIIHBx")
DESCRIPTOR = struct.Struct("<4I2H")


def raster(font, text):
    left, top, right, bottom = font.getbbox(text, direction="rtl", anchor="ls")
    width, height = (right - left) | 1, bottom - top
    image = Image.new("L", (width, height))
    ImageDraw.Draw(image).text((-left, -top), text, font=font, anchor="ls", direction="rtl", fill=255)
    packed = bytearray()
    for y in range(height):
        for x in range(0, width, 2):
            high = round(image.getpixel((x, y)) / 17)
            low = round(image.getpixel((x + 1, y)) / 17) if x + 1 < width else 0
            packed.append(high * 16 + low)
    return packed, (round(font.getlength(text) * 16), 0, width, height, left, -bottom)


def build(stock, font_path):
    if hashlib.sha256(stock).hexdigest() != STOCK_SHA:
        raise ValueError("stock main SHA-256 mismatch")
    if hashlib.sha256(font_path.read_bytes()).hexdigest() != FONT_SHA or not features.check_feature("raqm"):
        raise ValueError("expected pinned Noto Sans Arabic Regular and Pillow with RAQM")
    image = bytearray(stock)
    desc = FONT_DESC - BASE
    bitmap, records, maps, kern, scale, flags = DESCRIPTOR.unpack_from(stock, desc)
    pool = bytearray()

    def store(data, alignment=1):
        pool.extend(bytes((-len(pool)) % alignment))
        offset = len(pool)
        pool.extend(data)
        return bitmap + offset

    rows = []
    limit = 0
    for i in range(103):
        offset, advance, reserved, width, height, x, y = RECORD.unpack_from(stock, records - BASE + i * RECORD.size)
        size = (width // 2 + 1) * height
        pixels = stock[bitmap - BASE + offset:bitmap - BASE + offset + size]
        limit = max(limit, offset + size)
        # Identical embedded bitmaps share storage while retaining all glyph metrics.
        position = pool.find(pixels)
        if position < 0:
            position = store(pixels) - bitmap
        rows.append((position, advance, reserved, width, height, x, y))

    font = ImageFont.truetype(str(font_path), 17)
    for i, (english, arabic) in enumerate(LABELS):
        pixels, metrics = raster(font, arabic)
        rows.append((store(pixels) - bitmap, *metrics))
        original = english.encode() + bytes(1)
        start = stock.find(original, 0 if i < 2 else 0x7B5500 - BASE)
        if start < 1 or start % 4 or stock[start - 1]:
            raise ValueError(f"expected aligned label {english!r}")
        image[start:start + len(original)] = chr(0xE400 + i).encode().ljust(len(original), bytes(1))

    cmaps = [CMAP.unpack_from(stock, maps - BASE + i * CMAP.size) for i in range(flags & 511)]
    cmaps.append((0xE400, len(LABELS), 103, 0, 0, 0, 2))
    map_address = store(b"".join(CMAP.pack(*m) for m in sorted(cmaps)), 4)
    record_address = store(b"".join(RECORD.pack(*r) for r in rows), 4)
    if len(pool) > limit:
        raise ValueError("font exceeds original storage")
    image[bitmap - BASE:bitmap - BASE + len(pool)] = pool
    DESCRIPTOR.pack_into(image, desc, bitmap, record_address, map_address, kern, scale, flags + 1)
    if hashlib.sha256(image).hexdigest() != TESTED_SHA:
        raise ValueError("output differs from tested raster build")
    return image


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("stock", "font", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    result = build(args.stock.read_bytes(), args.font)
    with args.output.open("xb") as stream:
        stream.write(result)
