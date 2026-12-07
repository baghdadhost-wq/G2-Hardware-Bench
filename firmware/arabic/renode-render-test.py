# Renode IronPython test driver. The caller sets G2_RENDER_OUTPUT to an existing folder.
import os, json
from System import Array, Byte
from System.IO import File
from Antmicro.Renode.Core import EmulationManager
import time

root = os.environ['G2_RENDER_OUTPUT']
cases = json.loads(File.ReadAllText(os.path.join(root,'cases.json')))
machine = monitor.Machine
bus = machine.SystemBus
rows = []
for i, case in enumerate(cases):
    data = bytearray(case['text'].encode('utf8'))
    bus.WriteBytes(Array[Byte](list(data)), 0x20001100)
    bus.WriteDoubleWord(0x2000100c, int(case.get('paragraph', False)))
    bus.WriteDoubleWord(0x20001004, len(data))
    bus.WriteDoubleWord(0x20001000, 1)
    EmulationManager.Instance.CurrentEmulation.StartAll()
    deadline = time.time()+10
    while bus.ReadDoubleWord(0x20001000)!=2 and time.time()<deadline:
        time.sleep(0.005)
    machine.Pause()
    if bus.ReadDoubleWord(0x20001000)!=2: raise Exception('renderer timed out')
    advance = int(bus.ReadDoubleWord(0x20001008))
    if advance >= 0x80000000: advance -= 0x100000000
    rows.append(dict(index=i, advance=advance))
    File.WriteAllBytes(os.path.join(root,str(i)+'.raw'),bus.ReadBytes(0x20002000,256*48,True))
File.WriteAllText(os.path.join(root,'result.json'),json.dumps(rows))
