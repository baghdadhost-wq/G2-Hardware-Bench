"""Check Renode buffers against host C output; retain measurements without firmware."""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path

class Surface(ctypes.Structure):
    _fields_ = [("pixels",ctypes.c_void_p),("size",ctypes.c_uint32)] + [
        (k,ctypes.c_uint16) for k in ("width","height","stride","baseline")]

def main(root):
    fn = ctypes.CDLL(str((root/"text.so").resolve())).arabic_render
    fn.argtypes = [ctypes.c_char_p,ctypes.c_uint,ctypes.POINTER(Surface)]
    paragraph = ctypes.CDLL(str((root/"text.so").resolve())).arabic_paragraph
    paragraph.argtypes = fn.argtypes + [ctypes.c_uint]
    results=json.loads((root/"result.json").read_text())
    cases=json.loads((root/"cases.json").read_text())
    assert len(results)==len(cases)
    rows=[]
    for i,(result,case) in enumerate(zip(results,cases)):
        data=case["text"].encode()
        pixels=(ctypes.c_uint8*(256*48+2))()
        pixels[0]=pixels[-1]=165
        surface=Surface(ctypes.addressof(pixels)+1,256*48,256,48,256,30)
        if case.get("paragraph"):
            surface.baseline = 18
            advance = paragraph(data,len(data),ctypes.byref(surface),24)
        else:
            advance = fn(data,len(data),ctypes.byref(surface))
        raw=(root/f"{i}.raw").read_bytes()
        assert bytes(pixels[1:-1])==raw and pixels[0]==pixels[-1]==165
        assert result=={"index":i,"advance":advance}
        if case.get("paragraph"):
            if "error" in case:
                assert advance == case["error"] and not any(raw)
            else:
                assert advance == len(case["lines"])
                reference = (ctypes.c_uint8*(256*48))()
                for row, text in enumerate(case["lines"]):
                    line = text.encode()
                    view = Surface(ctypes.addressof(reference)+row*256*24,256*24,256,24,256,18)
                    assert fn(line,len(line),ctypes.byref(view)) >= 0
                assert bytes(reference) == raw
        elif i==6:
            assert advance==-1 and not any(raw)
        else:
            assert advance>0 and any(raw)
        rows.append(dict(text=case["text"],advance=advance,pixel_sha256=hashlib.sha256(raw).hexdigest()))
    assert rows[0]==rows[5]
    assert len({r["pixel_sha256"] for r in rows[:5]})==5
    print(json.dumps(dict(fixture_sha256=hashlib.sha256((root/"fixture.bin").read_bytes()).hexdigest(),
        backend="Renode 1.17.0, pinned Blackwall stock24 board, isolated ARM image",
        natural_phone_notification=False,rows=rows),ensure_ascii=False,indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("directory",type=Path)
    main(parser.parse_args().directory)
