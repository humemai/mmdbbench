#!/usr/bin/env python3
"""score.py STUDY OUTDIR: the verdicts of PREREG.md, written before any timed run. STUDY: smoke or main.

Per unit (wheel and shape) and per statement arm S the ratio S / A of `total_s` from ab.py (median of the per-round ratios, 95% interval),
the speedup of the wrapper (1 / ratio), the A/A control (Z / A) and the cell verdict. Writes OUTDIR/verdict.json and ab.txt. Exit 0 when every
gating figure is read, else 3.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan  # noqa: E402
import scorelib as L  # noqa: E402
from scorelib import fmt  # noqa: E402

EARNS_LO, REDUNDANT_HI, RSS_BAND = 1.05, 1.03, (0.95, 1.05)
s = L.Study(sys.argv[1], sys.argv[2], plan.units(sys.argv[1]), plan.reps)
figures, weak_units, cells = {}, [], {}
WHEEL = {"j": "JVM wheel (arcadedb-jvm)", "n": "native wheel (arcadedb)"}

print(f"# insert_many and graph_batch against plain SQL and Cypher loads: {s.study}\n")
print("Ratio = statement arm / wrapper (A) of `total_s`, the median of the per-round ratios [95% interval]; above 1 the statement form is slower "
      "than the wrapper. Speedup of the wrapper = 1 / ratio. Verdict per arm: EARNS (lower end above 1.05), REDUNDANT (upper end below 1.03), "
      "CLOSE otherwise; the cell verdict is REDUNDANT if any statement arm is, EARNS if every one is, else CLOSE. Round 0 is dropped by ab.py.")
for unit in s.units:
    if unit in s.not_run:
        continue
    unit_bad = s.checks(unit) if not s.smoke else []
    shape, arms = plan.shape(unit), plan.arms(unit)
    stm = [x for x in arms if x not in "AZ"]
    zt, zr = s.ab(unit, "total_s", "Z"), s.ab(unit, "peak_rss_mib", "Z")
    aa = []
    if zt is None or zt["med"] is None or zt["pairs"] < L.MIN_PAIRS:
        aa.append("A/A of total_s has fewer than 10 clean pairs")
    elif not zt["lo"] <= 1.0 <= zt["hi"]:
        aa.append("A/A of total_s excludes 1.00")
    if zr is None or zr["med"] is None or not RSS_BAND[0] <= zr["med"] <= RSS_BAND[1]:
        aa.append("A/A median of peak_rss_mib outside [0.95, 1.05]")
    if zt and zt["collision"]:
        aa.append("collision (another timed job overlapped)")
    rows, codes = [], {}
    for arm in stm:
        x = s.ab(unit, "total_s", arm)
        weak = []
        if x is None or x["med"] is None:
            weak.append("no pairs")
        else:
            if x["pairs"] < L.MIN_PAIRS:
                weak.append(f"{x['pairs']} clean pairs")
            if x["hi"] - x["lo"] > L.MAX_WIDTH * x["med"]:
                weak.append("interval wider than 0.10 x median")
            if x["collision"]:
                weak.append("collision")
        if unit_bad:
            verdict, code = "INVALID (the unit's checks)", "I"
        elif aa:
            verdict, code = "INVALID (A/A)", "I"
        elif weak:
            verdict, code = "WEAK", "W"
        elif x["lo"] > EARNS_LO:
            verdict, code = "EARNS", "E"
        elif x["hi"] < REDUNDANT_HI:
            verdict, code = "REDUNDANT", "R"
        else:
            verdict, code = "CLOSE", "C"
        gating = not s.smoke
        if gating and (weak or aa):
            weak_units.append(unit)
        if s.smoke:
            verdict = "not read (rehearsal)"
        elif not L.FINAL:
            verdict = "NOT READ (partial)"
        figures[f"{unit}/{arm}"] = {"verdict": verdict, "code": code, "gating": gating, "reasons": weak + aa, "ratio_vs_A": x, "aa_total": zt}
        codes[arm] = code
        rows.append((arm, x, verdict, weak + aa))
    if s.smoke or not L.FINAL or not codes or "I" in codes.values() or "W" in codes.values():
        cell = "not read"
    elif "R" in codes.values():
        cell = "REDUNDANT"
    elif all(c == "E" for c in codes.values()):
        cell = "EARNS"
    else:
        cell = "CLOSE"
    cells[unit] = cell
    print(f"\n## {unit}: {WHEEL[unit[0]]}, {shape}\n")
    print("| arm | form | clean pairs | S / A [95% CI] | wrapper speedup [95% CI] | verdict | why not read |\n|---|---|---|---|---|---|---|")
    for arm, x, verdict, why in rows:
        shown = L.FINAL and not s.smoke and x and x["med"] is not None
        print(f"| {arm} | {plan.NAME[shape][arm]} | {x['pairs'] if x else 0} | "
              + (f"{x['med']:.3f} [{x['lo']:.3f}, {x['hi']:.3f}]" if shown else "-") + " | "
              + (f"{1 / x['med']:.2f} [{1 / x['hi']:.2f}, {1 / x['lo']:.2f}]" if shown else "-") + f" | {verdict} | {'; '.join(why)} |")
    print(f"\nCell verdict: {cell}. A/A control (Z / A of total_s): "
          + (f"{zt['med']:.3f} [{zt['lo']:.3f}, {zt['hi']:.3f}], {zt['pairs']} clean pairs" if L.FINAL and zt and zt["med"] is not None else "-")
          + "; A/A peak_rss_mib: " + (f"{zr['med']:.3f}" if L.FINAL and zr and zr["med"] is not None else "-"))
    print("\nMedians over the rounds after 0 (reported only):\n\n| arm | total_s | gen_s | lookup_s | peak_rss_mib | db_bytes |\n|---|---|---|---|---|---|")
    for arm in arms:
        print(f"| {arm} | " + " | ".join(fmt(s.level(unit, n, arm)) for n in ("total_s", "gen_s", "lookup_s", "peak_rss_mib", "db_bytes")) + " |")
sys.exit(s.finish(figures, weak_units, {"cells": cells}))
