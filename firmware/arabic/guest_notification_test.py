"""Replay both stock notification inputs and a compiled Thumb label adapter."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, UC_PROT_READ, UC_PROT_EXEC
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                               UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_SP)
from android_widget_probe import RAM, TEST, VIEW, STACK, run_until, word
from notification_font_fixture import font_resource
from notification_probe import FIELDS, FLASH, MESSAGES, RECORD, STOCK

ENTRY = 0x00810000
# Known visual order, checked independently from the guest code.
VISUAL = {
    "موعد اليوم": "ﻡﻮﻴﻟﺍ ﺪﻋﻮﻣ",
    "المحاضرة الساعة 12": "12 ﺔﻋﺎﺴﻟﺍ ﺓﺮﺿﺎﺤﻤﻟﺍ",
    "رسالة": "ﺔﻟﺎﺳﺭ",
    "وصل ملف G2": "G2 ﻒﻠﻣ ﻞﺻﻭ",
}


def replay(main, sram, itcm, atlas, component):
    image, ram, tcm, code = [p.read_bytes() for p in (main, sram, itcm, component)]
    if hashlib.sha256(image).hexdigest() != STOCK or len(ram) != 0x380000 or len(tcm) != 0x40000:
        raise ValueError("Expected stock main and paired Blackwall stock24 memory snapshots")
    cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    for address, data, perm in ((FLASH, image, 5), (RAM, ram, 3), (0, tcm, 7),
                                (ENTRY, code, UC_PROT_READ | UC_PROT_EXEC)):
        cpu.mem_map(address, (len(data) + 4095) & ~4095, perm)
        cpu.mem_write(address, data)
    cpu.mem_map(TEST, STACK - TEST)
    font = font_resource(atlas, TEST + 0x2000)
    if len(font) > 0xc000 or word(cpu, 0x20005b54 + 24):
        raise ValueError("Unexpected font state")
    cpu.mem_write(TEST + 0x2000, font)
    cpu.mem_write(0x20005b54 + 24, struct.pack("<I", TEST + 0x2000))
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    registers = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)

    def call(entry, *args):
        for reg, value in zip(registers, args):
            cpu.reg_write(reg, value)
        cpu.reg_write(UC_ARM_REG_LR, FLASH | 1)
        run_until(cpu, entry, FLASH)
        if cpu.reg_read(UC_ARM_REG_SP) != STACK:
            raise RuntimeError("Unbalanced diagnostic call")
        return cpu.reg_read(UC_ARM_REG_R0)

    rows = []
    cases = [("android", *MESSAGES[0]), ("ios", *MESSAGES[1]),
             ("android", "ب" * 30, "Hello"), ("android", "", "")]
    for source, title, body in cases:
        record = RECORD if source == "ios" else TEST + 0x1000
        if source == "android":
            payload = {"android_notification": {"title": title, "message": body}}
            cpu.mem_write(TEST, json.dumps(payload, ensure_ascii=False).encode() + bytes(1))
            call(0x4a3e62, TEST, record)
        for field, value in zip(FIELDS, (title, body)):
            name, attribute, offset, capacity, start, stop, widget_offset = field
            raw = value.encode()
            if source == "ios":
                descriptor = bytearray(0x354 + len(raw))
                struct.pack_into("<HHB", descriptor, 6, 0, len(raw), attribute)
                descriptor[0x354:] = raw
                cpu.mem_write(TEST, bytes(descriptor))
                call(0x4e5788, TEST)
            if bytes(cpu.mem_read(record + offset, len(raw) + 1)) != raw + bytes(1):
                raise RuntimeError("Parser did not preserve the logical field")
            cpu.reg_write(UC_ARM_REG_R5, VIEW)
            cpu.reg_write(UC_ARM_REG_R6, record)
            run_until(cpu, start, stop)
            widget = word(cpu, VIEW + widget_offset)
            if cpu.reg_read(UC_ARM_REG_R0) != widget or cpu.reg_read(UC_ARM_REG_R1) != record + offset:
                raise RuntimeError("Unexpected stock view arguments")
            if call(ENTRY, widget, record + offset, capacity):
                raise RuntimeError("Guest adapter rejected fixture")
            expected = VISUAL.get(value, value)
            if value == "ب" * 30:
                expected = "ﺐ" + "ﺒ" * 28 + "ﺑ"
            encoded = expected.encode() + bytes(1)
            owned = word(cpu, widget + 44)
            if not RAM <= owned <= RAM + len(ram) - len(encoded):
                raise RuntimeError("Label did not allocate owned stock SRAM")
            if bytes(cpu.mem_read(owned, len(encoded))) != encoded:
                raise RuntimeError(f"Visual UTF-8 differs for {value!r}: {bytes(cpu.mem_read(owned,len(encoded)))!r}")
            if bytes(cpu.mem_read(record + offset, len(raw) + 1)) != raw + bytes(1):
                raise RuntimeError("Guest adapter changed the logical record")
            rows.append(dict(input=source, field=name, text=value, visual_bytes=len(encoded)-1))
    # Rejection must not replace an existing live label or read beyond its field.
    widget = word(cpu, VIEW + 8)
    call(ENTRY, widget, record + 0x68, 64)
    saved = word(cpu, widget + 44)
    rejection_codes = []
    for data, capacity, expected in [(b"x" * 64, 64, -2), ("🙂".encode() + bytes(1), 64, -1)]:
        cpu.mem_write(TEST, data)
        result = call(ENTRY, widget, TEST, capacity)
        if result != (expected & 0xffffffff) or word(cpu, widget + 44) != saved:
            raise RuntimeError("Rejected input changed the label")
        rejection_codes.append(expected)
    decoded = check_bitmaps(cpu, call, atlas)
    return dict(decoded_glyphs=decoded, rejection_codes=rejection_codes, stock_sha256=STOCK, component_sha256=hashlib.sha256(code).hexdigest(),
                scope="Consecutive widget updates in one snapshot; test-provided font and function entry", rows=rows)


def check_bitmaps(cpu, call, atlas):
    """Read the original LVGL decoder output and compare each pixel to the source atlas."""
    import re
    metrics, blob = atlas.read_text().split("static const uint8_t ink[] = {")
    ink = bytes(map(int, re.findall(r"\d+", blob)))
    font = 0x20005b54
    descriptor, draw, dest = TEST + 0x500, TEST + 0x550, TEST + 0x600
    total = 0
    for glyph in re.findall(r"\{([0-9, -]+)\}", metrics):
        cp, offset, _, _, width, height, _ = map(int, glyph.split(","))
        cpu.mem_write(descriptor, bytes(48))
        if call(word(cpu, font) & ~1, font, descriptor, cp, 0) != 1:
            raise ValueError(f"Missing glyph U+{cp:04X}")
        cpu.mem_write(descriptor, struct.pack("<I", font))
        stride = call(0x4a0180, width, 0xe)
        if stride < width or stride * height >= 0xa00:
            raise ValueError("Invalid glyph stride")
        cpu.mem_write(draw, bytes(32))
        cpu.mem_write(draw + 16, struct.pack("<I", dest))
        cpu.mem_write(dest, bytes([90]) * (stride * height + 1))
        if call(word(cpu, font + 4) & ~1, descriptor, draw) != draw:
            raise ValueError("Bitmap decode failed")
        mask = bytes(cpu.mem_read(dest, stride * height + 1))
        for y in range(height):
            for x in range(width):
                pair = ink[offset + y * ((width + 1) // 2) + x // 2]
                level = pair & 15 if x % 2 else pair >> 4
                if mask[y * stride + x] != level * 17:
                    raise ValueError(f"Glyph U+{cp:04X} differs at ({x}, {y})")
        if mask[-1] != 90:
            raise ValueError("Glyph decode wrote beyond the target")
        total += 1
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("main", "sram", "itcm", "atlas", "component"):
        parser.add_argument(name, type=Path)
    print(json.dumps(replay(**vars(parser.parse_args())), ensure_ascii=False, indent=2))
