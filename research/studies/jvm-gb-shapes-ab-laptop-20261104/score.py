#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-gb-shapes-ab-laptop-20261104 study (this folder) is finished. score.py OUT: reads OUT/ab.txt (ab.py blocks `== fig-<pair>-<unit>__<figure>`, written by run_ab.sh) and writes OUT/ab-score.md with the verdict of README.md's pre-written rule (DECISIONS #240).
GATING figures (6): vertices_us and edges_us of list_strings, dict, datetime: microseconds per row of the create_vertices / new_edges calls, B/A = the PR over main.
NO-HARM GUARD (2): vertices_us and edges_us of list_floats (a list of only numbers keeps main's path in the PR, so B should equal A; #240 point 7). REVISED 2026-11-04 after the untimed step-0 probe and BEFORE the first timed run (README "Revision before the first timed run").
CONTROLS (3): vertices_us, edges_us and wall_us of `scalar` (scalar properties, on the bulk path on both arms; wall_us = the whole graph_batch wall). INFO only: wall_us and rows_us of the shapes, rows_us of scalar, and the Z/A intervals.
THE RULE (written 2026-11-04 before any run; do not change the numbers here; a change after a run is a new study, #240 point 8):
  WEAK    fewer than 10 clean BvA pairs on any of the 11 deciding figures: exit 3, more rounds or a rerun, report nothing;
  INVALID the A/A control is not clean (any deciding figure's ZvA median outside [0.95, 1.05]) or ab.py printed a COLLISION: exit 4, rerun, report nothing;
  SHIP    every gating figure's BvA 95% CI upper end is < 0.90 AND no guard figure's CI lower end is > 1.03 AND every control's BvA median is within [0.97, 1.03];
  DROP    any gating figure's BvA 95% CI lower end is > 1.00, or any guard figure's CI lower end is > 1.05;
  GRAY    otherwise: the PR is not shown to help (no speed claim, report the intervals); at most ONE confirmatory rerun (OUT=ab2, identical arms, pins and rule), which is final.
Exit 0 = final (SHIP, DROP or GRAY), 3 = WEAK (more rounds can help), 4 = INVALID."""
import re, sys
out = sys.argv[1]; txt = open(out + "/ab.txt", errors="replace").read()
SHAPES = ["list_strings", "dict", "datetime"]; GUARD = [("list_floats", "vertices_us"), ("list_floats", "edges_us")]; GATING = ["vertices_us", "edges_us"]; CONTROL = [("scalar", "vertices_us"), ("scalar", "edges_us"), ("scalar", "wall_us")]
INFO = [(u, "wall_us") for u in SHAPES + ["list_floats"]] + [(u, "rows_us") for u in SHAPES + ["list_floats", "scalar"]]
R = {}
for blk in re.split(r"^== ", txt, flags=re.M)[1:]:
    m = re.match(r"fig-(\w+?)-(\w+?)__(\w+)", blk); c = re.search(r"clean pairs (\d+)", blk); i = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", blk)
    if m: R[(m[1], m[2], m[3])] = (int(c[1]) if c else 0, tuple(float(x) for x in i.groups()) if i else None)
def g(pair, u, f): return R.get((pair, u, f), (0, None))
gating = [(u, f) for u in SHAPES for f in GATING]; deciding = gating + GUARD + CONTROL
need_more = any(g("BvA", u, f)[0] < 10 or g("BvA", u, f)[1] is None for u, f in deciding)
z_bad = [f"{u}/{f} ZvA {g('ZvA', u, f)[1][0]:.3f}" for u, f in deciding if g("ZvA", u, f)[1] and not 0.95 <= g("ZvA", u, f)[1][0] <= 1.05]
collision = [l for l in txt.splitlines() if "COLLISION" in l and not l.startswith("collision check")]
win = {k: bool(g("BvA", *k)[1] and g("BvA", *k)[1][2] < 0.90) for k in gating}
worse = {k: bool(g("BvA", *k)[1] and g("BvA", *k)[1][1] > 1.0) for k in gating}
guard_ok = {k: bool(g("BvA", *k)[1] and g("BvA", *k)[1][1] <= 1.03) for k in GUARD}
guard_drop = {k: bool(g("BvA", *k)[1] and g("BvA", *k)[1][1] > 1.05) for k in GUARD}
ctrl_ok = {k: bool(g("BvA", *k)[1] and 0.97 <= g("BvA", *k)[1][0] <= 1.03) for k in CONTROL}
name = lambda k: f"{k[0]}/{k[1]}"
if need_more: verdict, rc = "WEAK: fewer than 10 clean pairs on a deciding figure; more rounds or a rerun, never report", 3
elif z_bad or collision: verdict, rc = "INVALID: " + ("; ".join(z_bad) if z_bad else "COLLISION in ab.txt") + " (rerun, report nothing)", 4
elif any(worse.values()) or any(guard_drop.values()): verdict, rc = "DROP: " + ", ".join([name(k) + " got slower (CI lower end > 1.00)" for k in gating if worse[k]] + [name(k) + " guard CI lower end > 1.05" for k in GUARD if guard_drop[k]]), 0
elif all(win.values()) and all(guard_ok.values()) and all(ctrl_ok.values()): verdict, rc = "SHIP: every gating interval has its upper end below 0.90, no list_floats guard interval has its lower end above 1.03, and every scalar control median is within [0.97, 1.03]", 0
else:
    why = [f"{name(k)} CI upper end not below 0.90" for k in gating if not win[k]] + [f"{name(k)} guard CI lower end above 1.03" for k in GUARD if not guard_ok[k]] + [f"{name(k)} control median outside [0.97, 1.03]" for k in CONTROL if not ctrl_ok[k]]
    verdict, rc = "GRAY: " + "; ".join(why) + " (no speed claim, report the intervals; one confirmatory rerun, then final)", 0
fmt = lambda ci: "%.3f [%.3f, %.3f]" % ci if ci else "-"
with open(out + "/ab-score.md", "w") as o:
    o.write("| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |\n|---|---|---|---|---|---|\n")
    for role, keys in (("gating", gating), ("guard", GUARD), ("control", CONTROL), ("info", INFO)):
        for k in keys:
            n, ci = g("BvA", *k); zn, zc = g("ZvA", *k)
            o.write(f"| {k[0]} | {k[1]} | {role} | {n} | {fmt(ci)} | {fmt(zc)} (n {zn}) |\n")
    o.write(f"\ngating upper < 0.90: { {name(k): v for k, v in win.items()} }; gating worse (lower > 1.00): { {name(k): v for k, v in worse.items()} }; guard lower <= 1.03: { {name(k): v for k, v in guard_ok.items()} }; guard lower > 1.05: { {name(k): v for k, v in guard_drop.items()} }; controls within [0.97, 1.03]: { {name(k): v for k, v in ctrl_ok.items()} }\nVERDICT: {verdict}\n{'WEAK' if rc == 3 else ('INVALID' if rc == 4 else 'ok')}\n")
print(verdict); sys.exit(rc)
