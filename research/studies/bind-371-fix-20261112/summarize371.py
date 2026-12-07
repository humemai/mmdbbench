"""Tables and the pre-registered acceptance of ArcadeData/arcadedb-python#371, generated from the CELL lines of the arm files of one run.

usage: python summarize371.py TAG [ARM_NAME ...]     reads arm-numpy-TAG.txt and arm-nonumpy-TAG.txt in this folder; ARM_NAME defaults to cand
A cell is "faster" or "slower" only when the ranges are separated (the slowest repeat of the faster side is quicker than the quickest of the other);
otherwise "not separated", whatever the ratio. Ratio = median(reference) / median(candidate), so above 1 the candidate is quicker.
"""

import json
import sys

tag = sys.argv[1]
names = sys.argv[2:] or ["cand"]
STEP = {"insert_many": "insert_many", "create_vertices": "create_vertices"}


def verdict(ref, cand):
    """ref, cand: [median, min, max] in microseconds per row."""
    if cand[2] < ref[1]:
        return "faster"
    if cand[1] > ref[2]:
        return "slower"
    return "not separated"


def label(c):
    n = c["n"]
    shape = {"3col_ascii": "3 columns", "8col_ascii": "8 columns", "8col_hangul": "8 columns, Hangul"}[c["shape"]]
    return f"{c['step']}, {shape}, {n:,} rows"


bad_tag, bad_main, soft = {}, {}, {}
for name in names:
    print(f"### {name}\n")
    for arm in ("numpy", "nonumpy"):
        cells = [json.loads(line[5:]) for line in open(f"arm-{arm}-{tag}.txt", encoding="utf-8") if line.startswith("CELL ")]
        assert len(cells) == 9, (arm, len(cells))
        print(f"{'numpy present' if arm == 'numpy' else 'numpy absent'} (median CPU microseconds per row; ratio above 1 means {name} is quicker)\n")
        print(f"| cell | 26.11.1 tag | main | {name} | json.dumps | tag to {name} | main to {name} | control: main to main |")
        print("|---|---|---|---|---|---|---|---|")
        for c in cells:
            us = c["us"]
            vt, vm = verdict(us["old"], us[name]), verdict(us["main"], us[name])
            rt, rm = us["old"][0] / us[name][0], us["main"][0] / us[name][0]
            if vt == "slower":
                bad_tag.setdefault(name, []).append((arm, label(c), rt))
            if arm == "numpy" and vm == "slower":
                bad_main.setdefault(name, []).append((arm, label(c), rm))
            if vt == "not separated" and rt < 1:
                soft.setdefault(name, []).append((arm, label(c), "tag", rt))
            if arm == "numpy" and vm == "not separated" and rm < 1:
                soft.setdefault(name, []).append((arm, label(c), "main", rm))
            print(f"| {label(c)} | {us['old'][0]:.3f} | {us['main'][0]:.3f} | {us[name][0]:.3f} | {us['floor'][0]:.3f} | {rt:.2f}x, {vt} | {rm:.2f}x, {vm} | {us['main'][0] / us['ctl'][0]:.2f}x, {verdict(us['main'], us['ctl'])} |")
        print()
print("### Acceptance (pre-registered in README.md)\n")
for name in names:
    a, b = bad_tag.get(name, []), bad_main.get(name, [])
    print(f"- {name}: cells (of 18) where it is slower than the 26.11.1 tag with separated ranges: {len(a)}" + "".join(f"; {x[0]}, {x[1]} ({x[2]:.2f}x)" for x in a))
    print(f"- {name}: cells (of 9, numpy present) where it is slower than main today with separated ranges: {len(b)}" + "".join(f"; {x[1]} ({x[2]:.2f}x)" for x in b))
    print(f"- {name}: acceptance {'MET' if not a and not b else 'NOT MET'}")
    s = soft.get(name, [])
    if s:
        print(f"- {name}: not separated but with a ratio below 1 (reported, not a failure): " + "; ".join(f"{x[0]}, {x[1]} against {x[2]} ({x[3]:.2f}x)" for x in s))
