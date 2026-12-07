#!/usr/bin/env python3
"""Compare out/neo4j-extras.txt (Neo4j 2026.08.1) with the ArcadeDB outputs of the same queries, per arm and JDK.

usage: neo_vs_arcade.py > out/neo_vs_arcade.txt
ArcadeDB rows printed as JSON (ParenthesizedLiteral, SimpleCaseList, Extra8994, Extra8996) are re-printed in
neo_extras.py's format (strings as code points); StringCodePoints and Extra8998 already print that format.
"""
import ast
import json
from pathlib import Path

O = Path(__file__).resolve().parent / "out"
GROUPS = {"ParenthesizedLiteral + Extra8994": ["ParenthesizedLiteral", "Extra8994"],
          "SimpleCaseList + Extra8996": ["SimpleCaseList", "Extra8996"],
          "StringCodePoints + Extra8998": ["StringCodePoints", "Extra8998"]}


def fmt(v):
    if isinstance(v, str):
        return "[" + "".join(f" U+{ord(c):04X}" for c in v) + " ]"
    if isinstance(v, list):
        return "[" + ", ".join(fmt(x) for x in v) + "]"
    return repr(v)


neo, cur = {}, None
for line in (O / "neo4j-extras.txt").read_text().splitlines():
    if line.startswith("=== "):
        cur = line[4:]
        neo[cur] = {}
    elif cur and "  ->  " in line:
        q, a = line.split("  ->  ", 1)
        neo[cur][q] = ast.literal_eval(a) if a.startswith("[") else a


def arcade(cls, arm):
    out = {}
    for line in (O / f"{cls}.{arm}.txt").read_text().splitlines()[3:]:
        if "  ->  " not in line:
            continue
        q, a = line.split("  ->  ", 1)
        if a.startswith("[{") or a == "[]":
            rows = json.loads("[" + a[1:-1] + "]") if a != "[]" else []
            out[q] = [" ".join(f"{k}={fmt(v)}" for k, v in r.items()) for r in rows]
        elif a.startswith("[") and cls in ("StringCodePoints", "Extra8998"):
            out[q] = [a[1:-1]] if a != "[]" else []
        else:
            out[q] = "ERROR " + a
    return out


for g, classes in GROUPS.items():
    for arm in ("before-25", "before-21", "oct-25", "oct-21", "after-25", "after-21"):
        got = {}
        for c in classes:
            got.update(arcade(c, arm))
        same = [q for q in neo[g] if q in got and got[q] == neo[g][q]]
        diff = [q for q in neo[g] if q in got and got[q] != neo[g][q]]
        missing = [q for q in neo[g] if q not in got]
        print(f"{g} {arm}: {len(same)} of {len(neo[g])} equal Neo4j" + (f", missing {missing}" if missing else ""))
        if arm.startswith("after"):
            for q in diff:
                print(f"   DIFF {q}\n      arcade {got[q]}\n      neo4j  {neo[g][q]}")
