#!/usr/bin/env python3
"""Decode every <name>.<k>.frame and compare with the old JSON text of the same batch (<name>.<k>.json): rows, meta, drained, bit for bit (floats as 8 bytes,
types included). usage: check_frames.py SRC OUTDIR   (SRC = bindings/python/src)"""
import glob, json, os, struct, sys
os.environ["ARCADEDB_BACKEND"] = "native"
sys.path.insert(0, sys.argv[1])
from arcadedb_embedded._native import codec, colres
OUT = sys.argv[2]
def norm(v):
    if isinstance(v, float): return ("f", "nan" if v != v else struct.pack("<d", v).hex())
    if isinstance(v, bool): return ("b", v)
    if isinstance(v, int): return ("i", v)
    if isinstance(v, (list, tuple)): return ("l", [norm(x) for x in v])
    if isinstance(v, dict): return ("m", [(k, norm(x)) for k, x in v.items()])  # key ORDER matters
    if isinstance(v, codec.RID): return ("R", v.text)
    return (type(v).__name__, repr(v))
bad = 0; frames = {}; jsons = {}
for f in sorted(glob.glob(f"{OUT}/*.frame")):
    base = f[:-6]; name = os.path.basename(base)
    raw = open(f, "rb").read()
    old = codec.loads(open(base + ".json").read())
    if raw[:1] == b"A":
        new = colres.decode(memoryview(raw)); kind = "frame"
    else:
        text = raw.split(b"\0", 1)[0].decode()
        floats = None
        if b',"bin":' in raw:
            import numpy as np
            i = text.rfind(',"bin":'); n = int(text[i + 7:-1]); off = (len(text.encode()) + 1 + 3) & ~3
            floats = np.frombuffer(raw[off:off + 4 * n], dtype=np.float32); text = text[:i] + "}"
        new = codec.loads(text, floats); kind = "json"
    q = name.split(".")[0]; (frames if kind == "frame" else jsons).setdefault(q, 0); (frames if kind == "frame" else jsons)[q] += 1
    # old text carries float[] as lists of doubles; the new floats widen the same way
    ok = norm(new["rows"]) == norm(old["rows"]) and norm(new["meta"]) == norm(old["meta"]) and new["drained"] == old["drained"] and new.get("rerr") == old.get("rerr")
    if not ok:
        bad += 1
        print("MISMATCH", name, kind, "rows", len(new["rows"]), len(old["rows"]))
        for a, b in zip(new["rows"], old["rows"]):
            if norm(a) != norm(b): print("  new", a, "\n  old", b); break
print("frames:", frames); print("json  :", jsons); print("mismatches:", bad)
sys.exit(1 if bad else 0)
