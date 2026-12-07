"""Build a two-line display diagnostic using individual Unicode glyph records."""
import argparse
import ctypes
import hashlib
import sys
from pathlib import Path

from PIL import ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_arabic_ui import BASE, FONT_DESC, FONT_SHA, TESTED_SHA, CMAP, RECORD, DESCRIPTOR, raster

# Verified offsets of the stock news panel strings, also used by the PUA build.
LABELS = ((0x7a91bc, 18), (0x791f3c, 27))


def make(ui, font_file, layout, text):
    if hashlib.sha256(ui).hexdigest() != TESTED_SHA:
        raise ValueError("unexpected source image")
    if hashlib.sha256(font_file.read_bytes()).hexdigest() != FONT_SHA:
        raise ValueError("unexpected font")
    data = text.encode()
    output = (ctypes.c_uint16 * 64)()
    fn = ctypes.CDLL(str(layout.resolve())).arabic_layout
    fn.argtypes = [ctypes.c_char_p, ctypes.c_uint, ctypes.POINTER(ctypes.c_uint16), ctypes.c_uint]
    n = fn(data, len(data), output, 64)
    if n <= 0:
        raise ValueError("unsupported input")
    visual = "".join(chr(cp) for cp in output[:n])
    img = bytearray(ui)
    for (address, size), line in zip(LABELS, (data, visual.encode())):
        if len(line) >= size:
            raise ValueError("label exceeds its original slot")
        img[address-BASE:address-BASE+size] = line.ljust(size, bytes(1))
    bitmap, records, maps, kern, scale, flags = DESCRIPTOR.unpack_from(ui, FONT_DESC-BASE)
    count = flags & 511
    old = [CMAP.unpack_from(ui, maps-BASE+i*CMAP.size) for i in range(count)]
    # The first sparse cmap contains SPACE, NBSP, then five symbols above Arabic.
    start, _, first, offsets, _, length, kind = old.pop(0)
    import struct
    points = [start + x[0] for x in struct.iter_unpack("<H",ui[offsets-BASE:offsets-BASE+2*length])]
    if kind != 3 or points != [32,160,0x263a,0x2665,0x2705,0x2728,0x2764]:
        raise ValueError("unexpected sparse map")
    # The prior build relocated the stock glyph descriptors. Only their former region
    # (103 records) is reused for the additional pixels and maps.
    arena = bytearray()
    arena_address = 0x685220
    def put(buf, align=1):
        arena.extend(bytes(-len(arena) % align))
        pos = arena_address + len(arena)
        arena.extend(buf)
        return pos
    for i, group in [(0,points[:2]),(2,points[2:])]:
        rel = put(b"".join(struct.pack("<H",cp-group[0]) for cp in group),2)
        old.append((group[0],group[-1]-group[0]+1,first+i,rel,0,len(group),3))
    font = ImageFont.truetype(str(font_file),17)
    cps = sorted({ord(ch) for ch in text+visual if ord(ch)>127})
    next_record = records + 112 * RECORD.size
    for i, cp in enumerate(cps):
        pixels, metrics = raster(font, chr(cp))
        at = next_record + i*RECORD.size
        if at + RECORD.size > bitmap+19744:
            raise ValueError("glyph descriptors exceed original storage")
        RECORD.pack_into(img,at-BASE,put(pixels)-bitmap,*metrics)
        old.append((cp,1,112+i,0,0,0,2))
    old.sort()
    if any(a[0]+a[1]>b[0] for a,b in zip(old,old[1:])):
        raise ValueError("overlapping character maps")
    table = put(b"".join(CMAP.pack(*m) for m in old),4)
    if len(arena)>103*RECORD.size:
        raise ValueError("glyph data exceeds original storage")
    img[arena_address-BASE:arena_address-BASE+len(arena)]=arena
    DESCRIPTOR.pack_into(img,FONT_DESC-BASE,bitmap,records,table,kern,scale,(flags & ~511)|len(old))
    return img


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("ui","font","layout","output"):
        parser.add_argument(arg,type=Path)
    parser.add_argument("--text", default="سلام")
    args=parser.parse_args()
    result=make(args.ui.read_bytes(),args.font,args.layout,args.text)
    with args.output.open("xb") as f:
        f.write(result)
