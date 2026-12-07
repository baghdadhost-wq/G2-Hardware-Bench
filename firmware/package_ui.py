"""Rebuild a local EVENOTA container for offline round-trip and emulator testing."""
import argparse
import hashlib
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "blackwall/tools"))
from blackwall_package import crc32c, parse_bundle
from build_arabic_ui import TESTED_SHA

PACKAGE_SHA = "363198f8d543a5c1181d8a213e9077285cb865700a1885c8dc7c1b9324fd0e05"


def rebuild(original, candidate):
    if hashlib.sha256(original).hexdigest() != PACKAGE_SHA:
        raise ValueError("unexpected reference bundle")
    if hashlib.sha256(candidate).hexdigest() != TESTED_SHA:
        raise ValueError("expected tested Arabic UI main")
    components = parse_bundle(original)
    result = bytearray(original)
    for index, component in enumerate(components):
        if component.type_id != 0:
            continue
        if len(component.payload) != len(candidate) + 32:
            raise ValueError("unexpected main length")
        entry = 64 + 16 * index
        offset = struct.unpack_from("<I", result, entry + 4)[0]
        payload = bytearray(component.payload[:32]) + candidate
        struct.pack_into("<I", payload, 4, zlib.crc32(payload[8:]))
        checksum = crc32c(payload)
        struct.pack_into("<I", result, entry + 12, checksum)
        struct.pack_into("<I", result, offset + 12, checksum)
        result[offset + 128:offset + 128 + len(payload)] = payload
    rebuilt = parse_bundle(result)
    if [c.payload[32:] for c in rebuilt if c.type_id == 0] != [candidate]:
        raise ValueError("main round-trip mismatch")
    if [c for c in rebuilt if c.type_id] != [c for c in components if c.type_id]:
        raise ValueError("non-main component changed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "candidate", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    data = rebuild(args.original.read_bytes(), args.candidate.read_bytes())
    with args.output.open("xb") as stream:
        stream.write(data)
