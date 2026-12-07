#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-create-vertices-jarray-ab-laptop-20261104 study (this folder) is finished. score.py OUT: reads OUT/ab.txt (ab.py blocks `== fig-<pair>-<unit>__<figure>`, written by run_ab.sh) and writes OUT/ab-score.md with the verdict of README.md's pre-written rule.
GATING figures: harness_load_us of the three units (l3d_sift, l3d_deep, e2_64): us per vertex of create_vertices + close for vectors built with to_java_float_array (the paper harness's shape), B/A = the PR over main.
CONTROL: ndarray_load_us of the same units (float32 ndarray rows, a path the PR does not touch). INFO only: *_rows_us, *_total_us, and the Z/A (A/A) intervals of the gating and control figures.
THE RULE (written 2026-11-04 before any run; do not change the numbers here):
  SHIP  if every gating figure's BvA 95% CI upper end is < 1.00 AND every control figure's BvA median is within [0.97, 1.03];
  DROP  if any gating figure's BvA 95% CI lower end is > 1.00;
  GRAY  otherwise (the PR is not shown to help: report the intervals, no speed claim).
Evaluable only with >= 10 clean pairs on each of the 6 deciding figures; with fewer the verdict is WEAK (exit 3: more rounds, or a rerun; never reported). A failed check (a run without CHECK ok) is not counted, it never counts as evidence either way.
Exit 0 = final, 3 = more rounds can help."""
import re, sys
out = sys.argv[1]; txt = open(out + "/ab.txt", errors="replace").read()
UNITS = ["l3d_sift", "l3d_deep", "e2_64"]; GATE = "harness_load_us"; CTRL = "ndarray_load_us"; INFO = ["harness_rows_us", "harness_total_us", "ndarray_rows_us", "ndarray_total_us"]
R = {}
for blk in re.split(r"^== ", txt, flags=re.M)[1:]:
    m = re.match(r"fig-(\w+?)-(\w+?)__(\w+)", blk); c = re.search(r"clean pairs (\d+)", blk); i = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", blk)
    if m: R[(m[1], m[2], m[3])] = (int(c[1]) if c else 0, tuple(float(x) for x in i.groups()) if i else None)
def g(pair, u, f): return R.get((pair, u, f), (0, None))
deciding = [(u, f) for u in UNITS for f in (GATE, CTRL)]
need_more = any(g("BvA", u, f)[0] < 10 or g("BvA", u, f)[1] is None for u, f in deciding)
win = {u: bool(g("BvA", u, GATE)[1] and g("BvA", u, GATE)[1][2] < 1.0) for u in UNITS}
worse = {u: bool(g("BvA", u, GATE)[1] and g("BvA", u, GATE)[1][1] > 1.0) for u in UNITS}
ctrl_ok = {u: bool(g("BvA", u, CTRL)[1] and 0.97 <= g("BvA", u, CTRL)[1][0] <= 1.03) for u in UNITS}
if need_more: verdict = "WEAK: fewer than 10 clean pairs on a deciding figure; more rounds or a rerun, never report"
elif any(worse.values()): verdict = "DROP: " + ", ".join(u for u in UNITS if worse[u]) + " harness_load_us got slower (CI lower end > 1.00)"
elif all(win.values()) and all(ctrl_ok.values()): verdict = "SHIP: every harness_load_us interval is below 1.00 and every ndarray control median is within [0.97, 1.03]"
else:
    why = [f"{u} harness_load_us CI upper end not below 1.00" for u in UNITS if not win[u]] + [f"{u} control median outside [0.97, 1.03]" for u in UNITS if not ctrl_ok[u]]
    verdict = "GRAY: " + "; ".join(why) + " (no speed claim, report the intervals)"
fmt = lambda ci: "%.3f [%.3f, %.3f]" % ci if ci else "-"
with open(out + "/ab-score.md", "w") as o:
    o.write("| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |\n|---|---|---|---|---|---|\n")
    for u in UNITS:
        for f, role in [(GATE, "gating"), (CTRL, "control")] + [(x, "info") for x in INFO]:
            n, ci = g("BvA", u, f); zn, zc = g("ZvA", u, f)
            o.write(f"| {u} | {f} | {role} | {n} | {fmt(ci)} | {fmt(zc)} (n {zn}) |\n")
    o.write(f"\ngating wins (upper < 1.00): {win}; gating worse (lower > 1.00): {worse}; control median within [0.97, 1.03]: {ctrl_ok}\nVERDICT: {verdict}\n{'WEAK' if need_more else 'ok'}\n")
print(verdict); sys.exit(3 if need_more else 0)
