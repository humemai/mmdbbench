#!/usr/bin/env python3
"""REMOVE WHEN: the resource-profile standard (PROPOSAL.md) is adopted or dropped.
fill_selftest.py LABEL=PATH/selftest.out [LABEL=PATH ...]: replace the block between the SELFTEST markers of PROPOSAL.md with the table, check and verdict lines
copied verbatim from the given selftest.out files (no number is typed). Run it with `uv run --no-project python -I`."""
import os, sys

H = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(H, "PROPOSAL.md")
s = open(p).read()
b, e = "<!-- SELFTEST:BEGIN -->", "<!-- SELFTEST:END -->"
assert s.count(b) == 1 and s.count(e) == 1
out = []
for arg in sys.argv[1:]:
    label, path = arg.split("=", 1)
    lines = open(path).read().splitlines()
    head = lines[0]
    out += [f"**{label}** (`{path}`; `{head[:140]}`)", ""]
    out += [l for l in lines if l.startswith("|")] + [""]
    out += ["```"] + [l for l in lines if l.startswith(("ok ", "FAIL", "SELFTEST", "info ", "ran "))] + ["```", ""]
new = s[:s.index(b) + len(b)] + "\n" + "\n".join(out) + "\n" + s[s.index(e):]
open(p, "w").write(new)
print("filled", len(out), "lines")
