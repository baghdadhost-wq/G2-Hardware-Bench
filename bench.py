"""Compare a stock G2 2.4 run with an equal-layout main image on the same board."""
import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BW = ROOT / "blackwall"
PROFILE = BW / "docs/data/original-boot-stock24-profile.json"
PROFILE_HASH = "d12c54784df5da10fdc277c31adc638057299c3a915c719e3da9039d63ba3664"
IMAGE = "ghcr.io/hmmhmmhm/blackwall-renode@sha256:4f5f20c390e8c0d2b6336cdb708023cd2110e98ebaed9ae59f995bc057cbc0f8"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(data, expected, name):
    if digest(data) != expected:
        raise ValueError(f"{name}: SHA-256 mismatch")
    return data


def profile():
    spec = json.loads(checked(PROFILE.read_bytes(), PROFILE_HASH, PROFILE.name))
    for name, item in spec["components"].items():
        checked((BW / item["path"]).read_bytes(), item["sha256"], name)
    return spec


def execute(work, reference, boot, result):
    result.mkdir()
    cmd = ["docker", "run", "--rm", "--platform", "linux/arm64",
           "--network", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges"]
    for path, target, writable in [(work, "/work", False), (reference, "/reference", False),
                                   (boot, "/input-boot.bin", False), (result, "/work-output", True)]:
        cmd += ["--volume", f"{path}:{target}:{'rw' if writable else 'ro'}"]
    cmd += [IMAGE, "--disable-gui", "--console", "-p", "-e", "quit", "/work/probe.resc"]
    with (result / "renode.log").open("wb") as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=420)
    return json.loads((result / "boot-reset.json").read_text())


def compare(args, spec):
    assets = spec["assets"]
    boot = checked(args.boot.read_bytes(), assets["boot"]["sha256"], "stock bootloader")
    stock = checked(args.stock.read_bytes(), assets["main"]["sha256"], "stock main")
    candidate = args.candidate.read_bytes()
    if len(candidate) != len(stock) or candidate[:8] != stock[:8]:
        raise ValueError("the pinned runtime requires the stock main length and reset vectors")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder).resolve()
        work = base / "work"
        work.mkdir()
        ref = base / "reference"
        ref.mkdir()
        for name, item in spec["components"].items():
            (work / name).write_bytes(checked((BW / item["path"]).read_bytes(), item["sha256"], name))
        for name in ("itcm", "sram"):
            info = assets[name]
            (ref / (name + "-fill.bin")).write_bytes(checked(bytes([0xa5]) * info["bytes"], info["sha256"], name))
        boot_path = base / "boot.bin"
        boot_path.write_bytes(boot)
        rows = {}
        for label, data in [("stock", stock), ("candidate", candidate)]:
            (ref / "main.bin").write_bytes(data)
            trace = execute(work, ref, boot_path, out / label)
            rows[label] = {"sha256": digest(data), "stop_reason": trace["stop_reason"],
                           "pc": trace["pc"], "points": trace["points"],
                           "policy": trace["policy"], "guards": trace["guards"],
                           "system_control_violations": trace["system_control_violations"]}
            (out / "comparison.json").write_text(json.dumps(rows, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify")
    run = commands.add_parser("compare")
    for name in ("boot", "stock", "candidate", "output"):
        run.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    spec = profile()
    if args.command == "verify":
        print(spec["profile_id"], len(spec["components"]), "component hashes verified")
    else:
        compare(args, spec)


if __name__ == "__main__":
    main()
