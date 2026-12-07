"""Run identical line-layout and error contracts on host and optional Thumb build."""
import argparse
import ctypes
import struct
from pathlib import Path

CASES = [
    ("", []), ("ب", [0xfe8f]), ("باب", [0xfe8f, 0xfe8e, 0xfe91]),
    ("ببب", [0xfe90, 0xfe92, 0xfe91]), ("لا", [0xfefb]),
    ("بلا", [0xfefc, 0xfe91]), ("سلام", [0xfee1, 0xfefc, 0xfeb3]),
    ("بَب", [0xfe90, 0xfe91, 0x64e]),
    ("مرحبا G2", [71, 50, 32, 0xfe8e, 0xfe92, 0xfea3, 0xfeae, 0xfee3]),
    ("س ١٢", [0x661, 0x662, 32, 0xfeb1]),
    ("١٢ ٣٤", [0x663, 0x664, 32, 0x661, 0x662]),
    ("س Even G2", [*map(ord, "Even G2"), 32, 0xfeb1]),
    ("س G2 12", [*map(ord, "G2 12"), 32, 0xfeb1]),
    ("س ١٢٫٥", [0x661, 0x662, 0x66b, 0x665, 32, 0xfeb1]),
    ("س 12:35", [*map(ord,"12:35"), 32, 0xfeb1]),
    ("سلام!", [33,0xfee1,0xfefc,0xfeb3]),
    ("س ۱۲", [0x6f1,0x6f2,32,0xfeb1]),
    ("ب" * 64, [0xfe90] + [0xfe92] * 62 + [0xfe91]),
]
ERRORS = [(b"\xd8",64,-1), ("َ".encode(),64,-1), (b"A"*65,64,-2),
          ("باب".encode(),2,-2), ("س🙂".encode(),64,-1), (b"\x01",64,-1)]
CANARY = b"\xa5" * 132


def host_runner(path):
    fn = ctypes.CDLL(str(path.resolve())).arabic_layout
    fn.argtypes = [ctypes.c_char_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    def run(data, capacity):
        storage = ctypes.create_string_buffer(CANARY)
        rc = fn(data, len(data), ctypes.byref(storage, 2), capacity)
        return rc, storage.raw[:len(CANARY)]
    return run


def thumb_runner(path):
    from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS
    from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP,
                                   UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
    cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    start, ram = 0x438000, 0x20000000
    code = path.read_bytes()
    cpu.mem_map(start, 0x2000)
    cpu.mem_write(start, code)
    cpu.mem_map(ram, 0x4000)
    def run(data, capacity):
        cpu.mem_write(ram, data or b"\0")
        cpu.mem_write(ram + 512, CANARY)
        stop = start + 0x1ffc
        for reg, val in [(UC_ARM_REG_R0,ram),(UC_ARM_REG_R1,len(data)),(UC_ARM_REG_R2,ram+514),
                         (UC_ARM_REG_R3,capacity),(UC_ARM_REG_SP,ram+0x4000),(UC_ARM_REG_LR,stop|1)]:
            cpu.reg_write(reg,val)
        cpu.emu_start(start|1,stop,count=100000)
        assert cpu.reg_read(UC_ARM_REG_PC)==stop and cpu.reg_read(UC_ARM_REG_SP)==ram+0x4000
        return ctypes.c_int32(cpu.reg_read(UC_ARM_REG_R0)).value, bytes(cpu.mem_read(ram+512,len(CANARY)))
    return run


def check(run):
    for text, expected in CASES:
        rc, data = run(text.encode(), 64)
        target = struct.pack("<"+"H"*len(expected),*expected)
        assert rc == len(expected) and data == CANARY[:2]+target+CANARY[2+len(target):], text
    for bad, cap, expected in ERRORS:
        assert run(bad,cap) == (expected,CANARY), bad


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("host",type=Path)
    parser.add_argument("--thumb",type=Path)
    args=parser.parse_args()
    check(host_runner(args.host))
    if args.thumb: check(thumb_runner(args.thumb))
    print(len(CASES)+len(ERRORS), "vectors per backend passed")
