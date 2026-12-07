"""Run the SRAM-input text fixture using the pinned Blackwall stock24 board."""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from bench import BW, profile

def main(out, renode):
    if (out/"result.json").exists():
        raise ValueError("use a fresh output directory")
    for name,item in profile()["components"].items():
        if name.endswith((".cs",".repl")):
            shutil.copyfile(BW/item["path"],out/name)
    shutil.copyfile(HERE/"render-cases.json",out/"cases.json")
    shutil.copyfile(HERE/"renode-render-test.py",out/"run.py")
    probe=(BW/"models/stock24/probe.resc").read_text().split("sysbus LoadBinary",1)[0]
    probe=probe.replace("/work/",str(out)+"/")
    probe+=f"sysbus LoadBinary @{out}/fixture.bin 0x438000\ncpu VectorTableOffset 0x438000\ninclude @{out}/run.py\nquit\n"
    script=out/"render.resc"
    script.write_text(probe)
    with (out/"renode.log").open("wb") as log:
        subprocess.run([str(renode),"--disable-gui","--console","-p","-e","quit",str(script)],
                       env={**os.environ,"G2_RENDER_OUTPUT":str(out)},stdout=log,stderr=subprocess.STDOUT,
                       stdin=subprocess.DEVNULL,timeout=90,check=True)
    if not (out/"result.json").is_file():
        raise RuntimeError("Renode terminated without returning the fixture results")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("renode",type=Path)
    a=p.parse_args()
    main(a.output.resolve(),a.renode.resolve())
