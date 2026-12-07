#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-async-proxy-ab-laptop-20261104 study (this folder) is finished. score.py OUT: reads OUT/ab.txt (ab.py blocks `== fig-<pair>-<unit>__<figure>`, written by run_ab.sh) and writes OUT/ab-score.md with the verdict of README.md's pre-written rule.
GATING figures: cb_us of the two units (create_record, command): us per record from first submission to wait_completion() with a Python callback on every submission, B/A = the PR over main.
CONTROL (one per run, named by the line `control <nocb|sync|sync_proc>` of OUT/arms.txt; without that line `sync_us` when OUT holds sync_us figures, else `nocb_us`): runs ab and ab-r2: nocb_us (no callback, an async path the PR was meant not to touch; it did move, both INVALID);
  run ab-r3: sync_us (a synchronous insert loop that never touches async_executor.py) measured in each callback unit's process, after its callback passes (it moved with the PR: main's per-callback proxy classes slowed even the synchronous loop, so it did not control; INVALID);
  run ab-r4 (control sync_proc, README section ab-r4): the same loop in its OWN fresh process, unit `sync`, figure `sync_us`: ONE control row, no callback unit carries a control. Deciding figures then: cb_us of create_record, cb_us of command, sync_us of sync (3). INFO only: the Z/A (A/A) intervals of the gating and control figures.
THE RULE (written 2026-11-04 before any run, unchanged for ab-r3 and ab-r4 by their README sections; do not change the numbers here; with sync_proc "every control figure" is the one sync_us of the sync unit):
  SHIP  if every gating figure's BvA 95% CI upper end is < 1.00 AND every control figure's BvA median is within [0.97, 1.03];
  DROP  if any gating figure's BvA 95% CI lower end is > 1.00;
  GRAY  otherwise (the PR is not shown to help: report the intervals, no speed claim).
Evaluable only with >= 10 clean pairs on each of the deciding figures (4; 3 with sync_proc); with fewer the verdict is WEAK (exit 3: more rounds, or a rerun; never reported). A failed check (a run without CHECK ok) is not counted, it never counts as evidence either way.
INFO line (no part of the verdict): NON-INFERIORITY margin of DECISIONS #240 point 7 = every gating CI lower end <= 1.03.
INVALID (exit 5, rounds cannot help: rerun, report nothing) = any Z/A (A/A) median of the deciding figures (4; 3 with sync_proc) outside [0.97, 1.03]; WEAK is checked first.
ERROR (exit 2, 2026-11-05): zero readable runs (no fig-*.jsonl row at all: every run lacked CHECK ok, a .meta or the arm's cfg=), or a deciding figure (gating or the control) with no row in a pair; never WEAK, because more rounds cannot help.
Exit 0 = final, 2 = error, 3 = more rounds can help, 5 = INVALID."""
import glob, os, re, sys
out = sys.argv[1]


def die(msg):
    print("ERROR: " + msg); sys.exit(2)


if not os.path.exists(out + "/ab.txt"): die(f"{out}/ab.txt does not exist (run_ab.sh writes it after to_jsonl.py)")
txt = open(out + "/ab.txt", errors="replace").read()
arms = open(out + "/arms.txt", errors="replace").read() if os.path.exists(out + "/arms.txt") else ""
ROWS = {}   # (pair, unit, figure) -> number of ab.py input rows in fig-*.jsonl (one per readable run)
for f in glob.glob(out + "/fig-*.jsonl"):
    m = re.match(r"fig-(\w+?)-(\w+?)__(\w+)\.jsonl$", os.path.basename(f))
    if m: ROWS[(m[1], m[2], m[3])] = sum(1 for line in open(f, errors="replace") if line.strip())
if sum(ROWS.values()) == 0: die(f"no readable runs under {out} (no row in any fig-*.jsonl: every ap.<arm>.<unit>.<k>.txt lacks CHECK ok, a .meta or the arm's cfg=); not WEAK, more rounds cannot help")
cm = re.search(r"^control (\w+)", arms, re.M)
ctl = cm[1] if cm else ("sync_proc" if any(k[1:] == ("sync", "sync_us") for k in ROWS) else "sync" if any(k[2] == "sync_us" for k in ROWS) else "nocb")
if ctl not in ("nocb", "sync", "sync_proc"): die(f"arms.txt names the control {ctl!r}, expected nocb or sync")
UNITS = ["create_record", "command"]; GATE = "cb_us"; CTRL = ("sync" if ctl == "sync_proc" else ctl) + "_us"; INFO = []
CONTROLS = [("sync", CTRL)] if ctl == "sync_proc" else [(u, CTRL) for u in UNITS]   # (unit, figure) of the control rows: one in its own process (ab-r4), else one per callback unit
deciding = [r for u in UNITS for r in [(u, GATE)] + [c for c in CONTROLS if c[0] == u]] + [c for c in CONTROLS if c[0] not in UNITS]
for pair in ("BvA", "ZvA"):
    for u, f in deciding:
        if ROWS.get((pair, u, f), 0) == 0: die(f"deciding figure {u} {f} has no row in the {pair} input (control is {CTRL}); the run does not contain the figures its arms.txt announces")
R = {}
for blk in re.split(r"^== ", txt, flags=re.M)[1:]:
    m = re.match(r"fig-(\w+?)-(\w+?)__(\w+)", blk); c = re.search(r"clean pairs (\d+)", blk); i = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", blk)
    if m: R[(m[1], m[2], m[3])] = (int(c[1]) if c else 0, tuple(float(x) for x in i.groups()) if i else None)
def g(pair, u, f): return R.get((pair, u, f), (0, None))
need_more = any(g("BvA", u, f)[0] < 10 or g("BvA", u, f)[1] is None for u, f in deciding)
win = {u: bool(g("BvA", u, GATE)[1] and g("BvA", u, GATE)[1][2] < 1.0) for u in UNITS}
worse = {u: bool(g("BvA", u, GATE)[1] and g("BvA", u, GATE)[1][1] > 1.0) for u in UNITS}
ctrl_ok = {u: bool(g("BvA", u, f)[1] and 0.97 <= g("BvA", u, f)[1][0] <= 1.03) for u, f in CONTROLS}
aa_bad = [f"{u} {f} Z/A median {g('ZvA', u, f)[1][0]:.3f}" for u, f in deciding if g("ZvA", u, f)[1] and not 0.97 <= g("ZvA", u, f)[1][0] <= 1.03]
if need_more: verdict = "WEAK: fewer than 10 clean pairs on a deciding figure; more rounds or a rerun, never report"
elif aa_bad: verdict = "INVALID: the A/A control is not clean (" + "; ".join(aa_bad) + "): rerun, report nothing"
elif any(worse.values()): verdict = "DROP: " + ", ".join(u for u in UNITS if worse[u]) + " cb_us got slower (CI lower end > 1.00)"
elif all(win.values()) and all(ctrl_ok.values()): verdict = f"SHIP: every cb_us interval is below 1.00 and every {CTRL} control median is within [0.97, 1.03]"
else:
    why = [f"{u} cb_us CI upper end not below 1.00" for u in UNITS if not win[u]] + [f"{u} control ({CTRL}) median outside [0.97, 1.03]" for u in ctrl_ok if not ctrl_ok[u]]
    verdict = "GRAY: " + "; ".join(why) + " (no speed claim, report the intervals)"
fmt = lambda ci: "%.3f [%.3f, %.3f]" % ci if ci else "-"
with open(out + "/ab-score.md", "w") as o:
    o.write("| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |\n|---|---|---|---|---|---|\n")
    for u, f, role in [(u, f, "gating" if f == GATE else "control") for u, f in deciding] + [(u, x, "info") for u in UNITS for x in INFO]:
        n, ci = g("BvA", u, f); zn, zc = g("ZvA", u, f)
        o.write(f"| {u} | {f} | {role} | {n} | {fmt(ci)} | {fmt(zc)} (n {zn}) |\n")
    noninf = {u: bool(g("BvA", u, GATE)[1] and g("BvA", u, GATE)[1][1] <= 1.03) for u in UNITS}
    o.write(f"\ncontrol figure: {CTRL}{' (own process)' if ctl == 'sync_proc' else ''}\ngating wins (upper < 1.00): {win}; gating worse (lower > 1.00): {worse}; control median within [0.97, 1.03]: {ctrl_ok}\nNON-INFERIORITY margin (DECISIONS #240 point 7, INFO, no part of the verdict; for an adoption on the type-object ground, no speed claim): every gating CI lower end <= 1.03: {all(noninf.values())} {noninf}\nVERDICT: {verdict}\n{'WEAK' if need_more else 'ok'}\n")
print(verdict); sys.exit(3 if need_more else (5 if aa_bad else 0))
