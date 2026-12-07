"""Check pixel-width wrapping and atomic label replacement on host and Thumb."""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                               UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP)

KEEP = b"previous\0" + bytes([165]) * 764
WORD = "سلام"
SHAPED = "ﻡﻼﺳ"
# 56 eight-byte words, 55 spaces, and 8 ASCII bytes total 511 bytes.
FULL = " ".join([WORD] * 56) + "\nABCDEFG"
CASES = [
    ("wide", "سلام باب G2", 120, 0, "G2 ﺏﺎﺑ ﻡﻼﺳ"),
    ("narrow", "سلام باب G2", 35, 0, "ﻡﻼﺳ\nﺏﺎﺑ\nG2"),
    ("mixed-last-line", "سلام باب G2", 60, 0, "ﻡﻼﺳ\nG2 ﺏﺎﺑ"),
    ("explicit-breaks", "سلام\n\nباب\n", 120, 0, "ﻡﻼﺳ\n\nﺏﺎﺑ\n"),
    ("full-field", FULL, 75, 0, "\n".join([SHAPED + " " + SHAPED] * 28 + ["ABCDEFG"])),
    ("word-overflow", WORD, 3, -2, None),
    ("late-unsupported", "سلام\n🙂", 120, -1, None),
    ("ascii", "Meeting at 12", 30, 0, "Meeting at 12"),
    ("empty", "", 45, 0, ""),
    ("no-width", WORD, 0, -1, None),
]


def main(library, binary):
    fn = ctypes.CDLL(str(library.resolve())).notification_label_update_width
    fn.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint, ctypes.c_uint]
    code = binary.read_bytes()
    cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    base, ram = 0x810000, 0x20000000
    stop = base + ((len(code) + 4095) & ~4095)
    cpu.mem_map(base, stop - base + 4096)
    cpu.mem_write(base, code)
    cpu.mem_map(ram, 0x8000)
    rows = []
    assert len(FULL.encode()) == 511
    for name, logical, width, rc, expected in CASES:
        data = logical.encode() + bytes(1)
        native = ctypes.create_string_buffer(KEEP, len(KEEP))
        result = fn(native, data, len(data), width)
        cpu.mem_write(ram, KEEP)
        cpu.mem_write(ram + 2048, data)
        for reg, val in [(UC_ARM_REG_R0, ram), (UC_ARM_REG_R1, ram + 2048), (UC_ARM_REG_R2, len(data)),
                         (UC_ARM_REG_R3, width), (UC_ARM_REG_SP, ram + 0x8000), (UC_ARM_REG_LR, stop | 1)]:
            cpu.reg_write(reg, val)
        cpu.emu_start(base | 1, stop, count=4000000)
        assert cpu.reg_read(UC_ARM_REG_PC) == stop and cpu.reg_read(UC_ARM_REG_SP) == ram + 0x8000, name
        assert result == ctypes.c_int32(cpu.reg_read(UC_ARM_REG_R0)).value == rc, name
        actual = bytes(cpu.mem_read(ram, len(KEEP)))
        assert actual == native.raw, name
        if expected is None:
            assert actual == KEEP, name
        else:
            prefix = expected.encode() + bytes(1)
            assert actual == prefix + KEEP[len(prefix):], name
        rows.append(dict(case=name, input_bytes=len(data)-1, width=width, result=rc,
                         lines=expected.count("\n")+1 if expected else 0))
    print(json.dumps(dict(thumb_sha256=hashlib.sha256(code).hexdigest(), tests=rows), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    main(args.library, args.binary)
