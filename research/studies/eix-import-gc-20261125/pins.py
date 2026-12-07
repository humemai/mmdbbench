#!/usr/bin/env python3
"""pins.py WHEEL OUT: write "sha256  path" for every file of the arcadedb package inside the wheel, and print the wheel's own sha256."""
import hashlib
import sys
import zipfile

wheel, out = sys.argv[1], sys.argv[2]
with open(wheel, "rb") as f:
    print(hashlib.sha256(f.read()).hexdigest())
with zipfile.ZipFile(wheel) as z, open(out, "w") as o:
    for name in sorted(z.namelist()):
        if name.startswith("arcadedb/") and not name.endswith("/") and "__pycache__" not in name:
            o.write(f"{hashlib.sha256(z.read(name)).hexdigest()}  {name}\n")
