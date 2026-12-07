#!/usr/bin/env python3
"""Line-by-line comparison of the repro outputs across arms and JDKs (out/<Class>.<arm>-<jdk>.txt).

usage: compare.py > out/compare.txt
Drops the two header lines and the version line, and the timing column of CypherNestSoe; prints, per class, whether
JDK 25 and 21 agree on each arm and whether oct agrees with before, then every line that differs between before and after.
"""
import re
from pathlib import Path

O = Path(__file__).resolve().parent / "out"
CLASSES = ["ParenthesizedLiteral", "SimpleCaseList", "StringCodePoints", "CypherNestSoe", "Extra8994", "Extra8996",
           "Extra8998", "Extra9051", "Extra9051Depth"]
ARMS = ["before", "oct", "after", "before-mc20000", "oct-mc20000", "after-mc20000"]


def body(path):
    if not path.exists():
        return None
    out = []
    for line in path.read_text().splitlines()[2:]:
        if re.match(r"^(ArcadeDB |version )", line):
            continue
        out.append(re.sub(r"\s+\d+ ms  ", "  ", line))
    return out


for c in CLASSES:
    got = {(a, j): body(O / f"{c}.{a}-{j}.txt") for a in ARMS for j in ("25", "21")}
    if all(v is None for v in got.values()):
        continue
    print(f"=== {c}")
    for a in ARMS:
        x, y = got[(a, "25")], got[(a, "21")]
        if x is None and y is None:
            continue
        print(f"  {a}: JDK 25 vs 21 {'identical' if x == y else 'DIFFER'}")
        if x != y and x and y:
            for i, (p, q) in enumerate(zip(x, y)):
                if p != q:
                    print(f"     25: {p}\n     21: {q}")
    for base in ("before", "before-mc20000"):
        o = base.replace("before", "oct")
        for j in ("25", "21"):
            if got[(base, j)] is not None and got[(o, j)] is not None:
                print(f"  {o} vs {base} JDK {j}: {'identical' if got[(base, j)] == got[(o, j)] else 'DIFFER'}")
                if got[(base, j)] != got[(o, j)]:
                    for p, q in zip(got[(base, j)], got[(o, j)]):
                        if p != q:
                            print(f"     {base}: {p}\n     {o}: {q}")
    for base in ("before", "before-mc20000"):
        aft = base.replace("before", "after")
        b, f = got[(base, "25")], got[(aft, "25")]
        if b is None or f is None:
            continue
        n = sum(1 for p, q in zip(b, f) if p != q)
        print(f"  {base} -> {aft} (JDK 25): {n} of {len(f)} lines differ" + ("" if len(b) == len(f) else f" (line counts {len(b)} vs {len(f)})"))
        for p, q in zip(b, f):
            if p != q:
                print(f"     - {p}\n     + {q}")
