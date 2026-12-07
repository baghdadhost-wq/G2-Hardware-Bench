"""Run stock Android JSON parsing and notification label updates in a boot snapshot."""
import argparse
import hashlib
import json
from pathlib import Path

from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_INVALID, UC_ERR_READ_UNMAPPED, UcError, Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, UC_PROT_EXEC, UC_PROT_READ
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
                               UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_SP)
from notification_font_fixture import font_resource, shape_text
from notification_probe import FIELDS, FLASH, MESSAGES, STOCK

RAM = 0x20000000
TEST = 0x21000000
RECORD = TEST + 0x1000
STACK = TEST + 0x10000
VIEW = 0x2007097c


def word(cpu, address):
    return int.from_bytes(cpu.mem_read(address, 4), "little")


def run_until(cpu, start, stop):
    cpu.emu_start(start | 1, stop, count=500000)
    if cpu.reg_read(UC_ARM_REG_PC) != stop:
        raise RuntimeError(f"Expected stock code to reach {stop:#x}")


def require_text(cpu, address, value):
    expected = value.encode() + bytes(1)
    if bytes(cpu.mem_read(address, len(expected))) != expected:
        raise ValueError(f"Unexpected label contents at {address:#x}")


def replay(main, sram, itcm, atlas=None, library=None):
    image, snapshot, tcm = [p.read_bytes() for p in (main, sram, itcm)]
    if hashlib.sha256(image).hexdigest() != STOCK or len(snapshot) != 0x380000 or len(tcm) != 0x40000:
        raise ValueError("Expected stock 2.4.0.24 and stock24 memory dumps")
    cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    cpu.mem_map(FLASH, (len(image) + 4095) & ~4095, UC_PROT_READ | UC_PROT_EXEC)
    cpu.mem_write(FLASH, image)
    for address, data in [(RAM, snapshot), (0, tcm)]:
        cpu.mem_map(address, len(data))
        cpu.mem_write(address, data)
    faults = []
    glyphs = []

    def observe_lookup(machine, address, size, context):
        font = machine.reg_read(UC_ARM_REG_R0)
        glyphs.append((machine.reg_read(UC_ARM_REG_R1), font, word(machine, font + 24)))

    cpu.hook_add(UC_HOOK_CODE, observe_lookup, begin=0x4da248, end=0x4da248)

    def invalid_read(machine, access, address, size, value, context):
        faults.append((machine.reg_read(UC_ARM_REG_PC), address))
        return False

    cpu.hook_add(UC_HOOK_MEM_INVALID, invalid_read)
    cpu.mem_map(TEST, STACK - TEST)
    if bool(atlas) != bool(library):
        raise ValueError("Provide both the atlas and layout library for the font fixture")
    if atlas:
        resource = font_resource(atlas, TEST + 0x2000)
        if len(resource) >= 0xc000 or word(cpu, 0x20005b54 + 24) != 0:
            raise ValueError("Unexpected fallback font or resource size")
        cpu.mem_write(TEST + 0x2000, resource)
        cpu.mem_write(0x20005b54 + 24, (TEST + 0x2000).to_bytes(4, "little"))
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    for offset, placeholder in [(8, "title"), (24, "detail")]:
        widget = word(cpu, VIEW + offset)
        if word(cpu, widget) != 0x7785dc:
            raise ValueError("Snapshot has a different notification view")
        require_text(cpu, word(cpu, widget + 44), placeholder)

    rows = []
    for sequence, (title, body) in enumerate([("First", "Hello"), *MESSAGES], 0):
        message = dict(title=title, message=body)
        payload = json.dumps({"android_notification": message}, ensure_ascii=False).encode() + bytes(1)
        cpu.mem_write(TEST, payload)
        cpu.reg_write(UC_ARM_REG_R0, TEST)
        cpu.reg_write(UC_ARM_REG_R1, RECORD)
        cpu.reg_write(UC_ARM_REG_LR, FLASH | 1)
        run_until(cpu, 0x4a3e62, FLASH)
        for field, value in zip(FIELDS, (title, body)):
            name, _, offset, _, start, call, widget_offset = field
            # Each widget trial starts from the state after the original parser returned.
            context = cpu.context_save()
            parsed_ram = bytes(cpu.mem_read(RAM, len(snapshot)))
            require_text(cpu, RECORD + offset, value)
            presented = shape_text(library, value) if atlas and sequence else value
            if presented != value:
                encoded = presented.encode() + bytes(1)
                if len(encoded) > field[3]:
                    raise ValueError("Shaped text exceeds test field")
                cpu.mem_write(RECORD + offset, encoded)
            cpu.reg_write(UC_ARM_REG_R5, VIEW)
            cpu.reg_write(UC_ARM_REG_R6, RECORD)
            run_until(cpu, start, call)
            widget = word(cpu, VIEW + widget_offset)
            if cpu.reg_read(UC_ARM_REG_R0) != widget or cpu.reg_read(UC_ARM_REG_R1) != RECORD + offset:
                raise ValueError("View selected an unexpected label or source")
            glyphs.clear()
            faults.clear()
            try:
                run_until(cpu, call, call + 4)
                returned = True
            except UcError as error:
                if error.errno != UC_ERR_READ_UNMAPPED or not faults or faults[-1] != (0x4da2a6, 0xa5a5a5a5):
                    raise
                returned = False
            if (sequence == 0 or atlas) and not returned:
                raise RuntimeError("Widget refresh did not return")

            owned = word(cpu, widget + 44)
            if not RAM <= owned < RAM + len(snapshot):
                raise ValueError("Label text was not allocated in guest SRAM")
            cpu.mem_write(RECORD + offset, bytes(len(presented.encode()) + 1))
            require_text(cpu, owned, presented)
            rows.append(dict(message=sequence, field=name, text=value,
                             widget=hex(widget), independent_copy=True, setter_returned=returned,
                             last_lookup=None if not glyphs else [hex(n) for n in glyphs[-1]],
                             fault=None if returned else [hex(n) for n in faults[-1]]))
            cpu.context_restore(context)
            cpu.mem_write(RAM, parsed_ram)

    return dict(stock=STOCK, sram=hashlib.sha256(snapshot).hexdigest(), itcm=hashlib.sha256(tcm).hexdigest(),
                diagnostic_font=bool(atlas), scope="Stock parser, separate original view and setter trials; no BLE or panel capture",
                results=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("main", "sram", "itcm"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--atlas", type=Path)
    parser.add_argument("--library", type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.main, args.sram, args.itcm, args.atlas, args.library), ensure_ascii=False, indent=2))
