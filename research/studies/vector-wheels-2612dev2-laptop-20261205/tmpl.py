#!/usr/bin/env python3
"""tmpl.py SHAPE DBDIR ROOT: the one template of this study (untimed, once per pinned native wheel, CELL_TREE): an EMPTY database, closed.
Every run copies it, loads its vectors and builds its index itself, because the build is a timed figure. It also checks the two SIFT
files against their pinned sha256 and writes ROOT/data.json. Prints "TEMPLATE ok SHAPE"."""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.environ["CELL_TREE"])
import arcadedb as a  # noqa: E402
import gen as S  # noqa: E402

SHAPE, OUT, ROOT = sys.argv[1], sys.argv[2], sys.argv[3]
ok = a.__backend__ == "native" and SHAPE == "v"
found = {}
for name, want in S.SIFT_SHA256.items():
    h = hashlib.sha256()
    with open(os.path.join(S.SIFT, name), "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    found[name] = {"sha256": h.hexdigest(), "bytes": os.path.getsize(os.path.join(S.SIFT, name))}
    ok = ok and h.hexdigest() == want
    print(f"data {name} {h.hexdigest()} {'ok' if h.hexdigest() == want else 'DIFFERS from the pin ' + want}", flush=True)
with open(os.path.join(ROOT, "data.json"), "w") as f:
    json.dump(found, f, sort_keys=True)
db = a.create_database(OUT)
db.close()
print(f"TEMPLATE ok {SHAPE}" if ok else f"TEMPLATE failed {SHAPE}", flush=True)
sys.stdout.flush()
os._exit(0 if ok else 1)
