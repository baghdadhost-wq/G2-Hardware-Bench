import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import bench


class FixedBoard(unittest.TestCase):
    def test_reference_lock(self):
        self.assertEqual(bench.profile()["profile_id"], "stock24-original-boot-screen-v1")
        with self.assertRaises(ValueError):
            bench.checked(b"changed", bench.PROFILE_HASH, "profile")

    def test_paired_inputs_and_guards(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)
            args = SimpleNamespace(**{n: p/n for n in ("boot", "stock", "candidate", "output")})
            args.boot.write_bytes(b"boot")
            args.stock.write_bytes(b"vectors!stock")
            args.candidate.write_bytes(b"vectors!other")
            spec = bench.profile()
            for key, data in [("boot", b"boot"), ("main", b"vectors!stock")]:
                spec["assets"][key]["sha256"] = hashlib.sha256(data).hexdigest()
            seen = []
            def record(work, ref, boot, out):
                seen.append(((work / "board.repl").read_bytes(), boot.read_bytes(),
                             (ref / "main.bin").read_bytes()))
                return dict(stop_reason="fixture", pc=0, points=[], policy={}, guards=[], system_control_violations=0)
            with patch.object(bench, "execute", record):
                bench.compare(args, spec)
                self.assertEqual(seen[0][:2], seen[1][:2])
                self.assertEqual([row[2] for row in seen], [b"vectors!stock", b"vectors!other"])
                self.assertEqual(set(json.loads((args.output/"comparison.json").read_text())), {"stock", "candidate"})
                for invalid in (b"vectors!shorter", b"changed!other"):
                    args.candidate.write_bytes(invalid)
                    with self.assertRaises(ValueError):
                        bench.compare(args, spec)
