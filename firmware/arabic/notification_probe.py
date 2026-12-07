"""Replay two iOS notification attributes against read-only stock 2.4.0.24.
Usage: python notification_probe.py main.bin text.so [--sram stock-snapshot.bin]
Requires Unicorn 2.1.4. Build text.so using the commands in RUNTIME.md.
"""
import argparse
import ctypes
import hashlib
import json
import struct
from pathlib import Path

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_PROT_READ, UC_PROT_EXEC
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R5,
                               UC_ARM_REG_R6, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC)
from check_render import Surface

STOCK = "df8cfddf3bd29a8351129a8364a8e0dafb347ffc7bfcbca5b52fdd973a7cce4a"
FLASH = 0x438000
RECORD = 0x2006ef04
DESCRIPTOR = 0x21000000
WIDGETS = DESCRIPTOR + 0x1000
RETURN = FLASH
FIELDS = (
    ("title", 1, 0x68, 64, 0x593d7e, 0x593d84, 8),
    ("body", 3, 0xe8, 512, 0x593dca, 0x593dd0, 24),
)
MESSAGES = [("موعد اليوم", "المحاضرة الساعة 12"), ("رسالة", "وصل ملف G2")]


def execute(cpu, start, stop):
    cpu.emu_start(start | 1, stop, count=10000)
    if cpu.reg_read(UC_ARM_REG_PC) != stop:
        raise RuntimeError(f"stock code did not reach {stop:#x}")


def replay(main, library, sram):
    image = main.read_bytes()
    if hashlib.sha256(image).hexdigest() != STOCK:
        raise ValueError("Expected stock 2.4.0.24 main")
    cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    cpu.mem_map(FLASH, (len(image) + 4095) & ~4095, UC_PROT_READ | UC_PROT_EXEC)
    cpu.mem_write(FLASH, image)
    cpu.mem_map(0x20000000, 0x380000)
    if sram:
        snapshot = sram.read_bytes()
        if len(snapshot) != 0x380000:
            raise ValueError("Expected 3.5 MiB stock SRAM")
        cpu.mem_write(0x20000000, snapshot)
    cpu.mem_map(DESCRIPTOR, 0x4000)
    cpu.reg_write(UC_ARM_REG_SP, DESCRIPTOR + 0x4000)
    paragraph = ctypes.CDLL(str(library.resolve())).arabic_paragraph
    paragraph.argtypes = [ctypes.c_char_p, ctypes.c_uint, ctypes.POINTER(Surface), ctypes.c_uint]
    results = []
    for message in MESSAGES:
        for field, value in zip(FIELDS, message):
            name, attribute, offset, capacity, start, stop, widget_offset = field
            data = value.encode()
            descriptor = bytearray(0x354 + len(data))
            struct.pack_into("<HHB", descriptor, 6, 0, len(data), attribute)
            descriptor[0x354:] = data
            cpu.mem_write(DESCRIPTOR, bytes(descriptor))
            cpu.reg_write(UC_ARM_REG_R0, DESCRIPTOR)
            cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
            execute(cpu, 0x4e5788, RETURN)

            # Replay the real list-view argument loads, supplying its record and widget table.
            cpu.mem_write(WIDGETS + widget_offset, struct.pack("<I", WIDGETS + 0x100 + widget_offset))
            cpu.reg_write(UC_ARM_REG_R6, RECORD)
            cpu.reg_write(UC_ARM_REG_R5, WIDGETS)
            execute(cpu, start, stop)
            address = cpu.reg_read(UC_ARM_REG_R1)
            actual = bytes(cpu.mem_read(address, capacity)).partition(b"\0")[0]
            if address != RECORD + offset or actual != data:
                raise RuntimeError(f"{name} bytes differ at label call")
            pixels = ctypes.create_string_buffer(256 * 48)
            surface = Surface(ctypes.addressof(pixels), len(pixels), 256, 48, 256, 18)
            rows = paragraph(actual, len(actual), ctypes.byref(surface), 24)
            if rows < 1 or not any(pixels.raw):
                raise RuntimeError(f"{name} failed to render")
            results.append(dict(field=name, text=value, rows=rows,
                                pixel_sha256=hashlib.sha256(pixels.raw).hexdigest()))
    if len({r["pixel_sha256"] for r in results}) != len(results):
        raise RuntimeError("Expected four distinct raster outputs")
    return dict(main_sha256=STOCK, sram_snapshot_sha256=hashlib.sha256(snapshot).hexdigest() if sram else None,
                scope="isolated stock iOS callback and UI argument loads; host Arabic renderer; no BLE or panel", results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("main", type=Path)
    parser.add_argument("library", type=Path)
    parser.add_argument("--sram", type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.main, args.library, args.sram), ensure_ascii=False, indent=2))
