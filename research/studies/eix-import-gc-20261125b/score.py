#!/usr/bin/env python3
"""score.py OUTDIR: the verdict of README.md, written before any timed run.

Per size: IMPORT DATABASE wall time of arm B and of the A/A arm Z against arm A, through ab.py (round 0 dropped, median of the per-round
ratios, 95% bootstrap interval). Prints the report (markdown), writes OUTDIR/verdict.json and OUTDIR/ab.txt. Exit 3 on INVALID or WEAK.
"""
import glob
import json
import os
import re
import statistics
import subprocess
import sys

import common as c

HERE = os.path.dirname(os.path.abspath(__file__))
outdir = sys.argv[1]
MIN_PAIRS = int(os.environ["KIT_MIN_PAIRS"])
WIDTH = float(os.environ["KIT_MAX_WIDTH"])
SHIP_BELOW = float(os.environ["KIT_SHIP_BELOW"])
GROWTH = float(os.environ["KIT_GROWTH_LIMIT"])
BAND = (0.97, 1.03)
SMALL, BIG = int(os.environ["KIT_N_SMALL"]), int(os.environ["KIT_N_BIG"])
FIGURES = ["wall_s", "gunzip_s", "cpu_s", "hwm_mib", "anon_mib", "write_bytes", "db_bytes"]
ROLE = {"wall_s": "gating", "gunzip_s": "control"}

records = []
for f in sorted(glob.glob(os.path.join(outdir, "raw", "*.[0-9][0-9].json"))):
    rec = json.load(open(f))
    if os.path.exists(os.path.join(outdir, "raw", f"{rec['n']}.r{rec['round']:02d}.done")):
        records.append(rec)
failed = [f"{r['n']} {r['arm']} round {r['round']}: " + "; ".join(r["fails"]) for r in records if r["fails"]]
good = [r for r in records if not r["fails"]]
engines = {r["phases"]["import"]["identity"]["engine"] for r in good}
heaps = sorted({r["phases"]["import"]["identity"]["max_heap_bytes"] for r in good})
os.makedirs(os.path.join(outdir, "fig"), exist_ok=True)
abtext = []


def row(rec, arm, value):
    m = rec["phases"]["import"]["meta"]
    return {"round": rec["round"], "arm": arm, "value": value, "t0": m["t0"], "t1": m["t1"], "throttle_ms": m["throttle_ms"], "ncores": m["ncores"]}


def ab(name, rows):
    if not rows:
        return None
    path = os.path.join(outdir, "fig", f"{name}.jsonl")
    with open(path, "w") as f:
        f.write("".join(json.dumps(x) + "\n" for x in rows))
    out = subprocess.run([sys.executable, os.path.join(HERE, "ab.py"), path], capture_output=True, text=True, check=True).stdout
    abtext.append(f"== {name}\n{out}")
    found = re.search(r"clean pairs (\d+)", out)
    pairs = int(found.group(1)) if found else 0
    m = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    med, lo, hi = (float(x) for x in m.groups()) if m else (None, None, None)
    return {"pairs": pairs, "med": med, "lo": lo, "hi": hi}


def usable(x):
    return bool(x and x["pairs"] >= MIN_PAIRS and x["med"] is not None)


def fmt(x):
    if not x:
        return "- | -"
    return f"{x['pairs']} | " + (f"{x['med']:.3f} [{x['lo']:.3f}, {x['hi']:.3f}]" if x["med"] is not None else "-")


def span(values):
    return f"{statistics.median(values):.6g} ({min(values):.6g} to {max(values):.6g})" if values else "-"


print(f"# Native import and initial heap, arcadedb {os.environ['KIT_WHEEL_VERSION']}, engine {', '.join(sorted(engines)) or '?'}\n")
print(f"Arms: A package default, B with {os.environ['KIT_ARGS_B']}, Z A again. Graph shape, {SMALL} and {BIG} vertices ({c.records_of('graph', SMALL)} and {c.records_of('graph', BIG)} records). "
      "Ratios are arm / A; below 1.00 the arm is faster or smaller. Round 0 is dropped by ab.py.\n")
table, weak, invalid, weak_sizes = {}, [], [], []
for n in (SMALL, BIG):
    print(f"## {n} vertices\n\n| pair | figure | role | clean pairs | median ratio [95% CI] |\n|---|---|---|---|---|")
    for num in "ZB":
        for figure in FIGURES:
            rows = [row(r, "A" if r["arm"] == "A" else "B", r["phases"]["import"][figure]) for r in sorted(good, key=lambda r: (r["round"], r["arm"]))
                    if r["n"] == n and r["arm"] in (num, "A") and r["phases"]["import"].get(figure, 0) > 0]
            x = table[(n, num, figure)] = ab(f"{n}-{num}vA-{figure}", rows)
            role = "A/A" if num == "Z" else ROLE.get(figure, "info")
            print(f"| {num} / A | {figure} | {role} | {fmt(x)} |")
    print("\nLevels, median (min to max), every finished round:\n\n| figure | A | B | Z |\n|---|---|---|---|")
    for figure in FIGURES:
        print(f"| {figure} | " + " | ".join(span([r["phases"]["import"][figure] for r in good if r["n"] == n and r["arm"] == a and figure in r["phases"]["import"]]) for a in "ABZ") + " |")
    aa = table[(n, "Z", "wall_s")]
    if usable(aa) and not (aa["lo"] <= 1.0 <= aa["hi"] or (BAND[0] <= aa["lo"] and aa["hi"] <= BAND[1])):
        invalid.append(f"{n}: A/A not clean on wall_s ({fmt(aa)})")
    for num in "ZB":
        x = table[(n, num, "wall_s")]
        if not usable(x) or x["hi"] - x["lo"] > WIDTH * max(1.0, x["med"]):
            weak.append(f"{n}: {num}/A wall_s has too few clean pairs or a wide interval ({fmt(x)})")
            weak_sizes.append(n)
    print()

# growth of the per-record time from the small to the large size, inside each arm, paired by round (information)
print("## Growth of the import time per record, large size over small (information)\n\n| arm | clean pairs | median ratio [95% CI] |\n|---|---|---|")
growth = {}
for arm in "ABZ":
    rows = [row(r, "A" if r["n"] == SMALL else "B", r["phases"]["import"]["wall_s"] * 1e6 / c.records_of("graph", r["n"]))
            for r in sorted(good, key=lambda r: (r["round"], r["n"])) if r["arm"] == arm]
    growth[arm] = ab(f"growth-{arm}", rows)
    print(f"| {arm} | {fmt(growth[arm])} |")

# the profile: collector log of one untimed import per size and arm
try:
    prof = json.load(open(os.path.join(outdir, "profile.json")))
except OSError:
    prof = []
print("\n## Collector profile (one untimed import per size and arm, -XX:+PrintGC)\n\n| vertices | arm | isolate arguments | collector lines | lines with Full | max heap bytes | peak MiB | ok |\n|---|---|---|---|---|---|---|---|")
for p in prof:
    print(f"| {p['n']} | {p['arm']} | `{p['isolate']}` | {p['gc_lines']} | {p['full_gc_lines']} | {p['max_heap_bytes']} | {p['hwm_mib']} | {p['ok']} |")
at_big = {p["arm"]: p for p in prof if p["n"] == BIG}
if prof and not (at_big.get("A", {}).get("ok") and at_big.get("B", {}).get("ok") and at_big["A"]["gc_lines"] > at_big["B"]["gc_lines"]):
    invalid.append("arm B does not log fewer collector lines than arm A at the large size, or a profile import failed: the setting is not shown in force")
if failed:
    invalid.append("a cell failed or the imported database differed from the generator")
if len(engines) > 1 or len(heaps) > 1:
    invalid.append(f"the engine or the maximum heap differs between cells: {sorted(engines)} {heaps}")
if not records:
    invalid.append("no complete unit")
if not prof:
    weak.append("the collector profile has not run yet")

control = table.get((BIG, "B", "gunzip_s"))
control_ok = usable(control) and (BAND[0] <= control["med"] <= BAND[1] or (BAND[0] <= control["lo"] and control["hi"] <= BAND[1]))
verdict = "INVALID" if invalid else "WEAK" if weak else None
if verdict is None:
    small_x, big_x = table[(SMALL, "B", "wall_s")], table[(BIG, "B", "wall_s")]
    if big_x["lo"] > BAND[1] or small_x["lo"] > BAND[1]:
        verdict = "DROP"
    elif big_x["hi"] < SHIP_BELOW and control_ok:
        verdict = "SHIP"
    else:
        verdict = "GRAY"
grown = "not scored"
if usable(growth["A"]) and usable(growth["B"]):
    if growth["A"]["lo"] <= GROWTH:
        grown = "the growth is not reproduced in arm A"
    elif growth["B"]["hi"] <= GROWTH:
        grown = "reproduced in arm A and removed in arm B"
    else:
        grown = "reproduced in arm A and not shown removed in arm B"
print(f"\n## Verdict\n\nVerdict: {verdict}. Control (gunzip, B/A at the large size) {'inside' if control_ok else 'NOT inside'} its band. Growth (information): {grown}.\n")
print("\n".join("- INVALID " + x for x in invalid) or "No INVALID finding.")
print("\n".join("- WEAK " + x for x in weak) or "No WEAK figure.")
if failed:
    print("\nFailed cells:\n\n" + "\n".join("- " + x for x in failed))
with open(os.path.join(outdir, "verdict.json"), "w") as f:
    json.dump({"verdict": verdict, "growth": grown, "weak_sizes": sorted(set(weak_sizes)), "invalid": invalid, "weak": weak, "failed_cells": failed,
               "engines": sorted(engines), "max_heap_bytes": heaps, "control_ok": control_ok}, f, indent=1)
with open(os.path.join(outdir, "ab.txt"), "w") as f:
    f.write("\n".join(abtext))
sys.exit(3 if verdict in ("INVALID", "WEAK") else 0)
