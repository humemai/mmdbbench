#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-reader-crossings-ab-laptop-20261104 study (this folder) is finished. score.py OUT: reads OUT/ab.txt (ab.py blocks `== fig-<pair>-<unit>__<figure>`, written by run_ab.sh) and writes OUT/ab-score.md with the verdict of README.md's pre-written rule.
GATING (4): doc_to_dict_us on doc3 and doc12; iter_dict_us on iter100 and iter10000 (us per record or row, B/A = the PR over main).
CONTROL (4): the figure `control figure:` of OUT/arms.txt names (no such line: json_list_us, the control of ab and ab-r2) on the same four units: json_list_us (to_json_list over the same rows, includes the query) or, since ab-r3, conv_ctl_us (json.dumps of rows already fetched; README "ab-r3"); the other of the two is INFO.
INFO only: result_to_dict_us, names_us (doc units), iter_only_us (iter units), json_list_us when the control is conv_ctl_us, and the Z/A (A/A) intervals.
THE RULE (written 2026-11-04 before any run; do not change the numbers here):
  INVALID if the A/A control is not clean: the ZvA median of any of the 8 deciding figures is outside [0.95, 1.05] (exit 4: rerun, report nothing; at most two reruns, then the mini);
  SHIP   if every gating figure's BvA 95% CI upper end is < 0.90 AND every control figure's BvA median is within [0.95, 1.05];
  DROP   if any gating figure's BvA 95% CI lower end is > 1.00;
  GRAY   otherwise (not shown to help at the 10% bar: report the intervals, no speed claim; ONE confirmatory rerun, README).
Evaluable only with >= 10 clean pairs on each of the 8 deciding figures (BvA and ZvA); with fewer the verdict is WEAK (exit 3: more rounds, or a rerun; never reported). A failed check (a run without CHECK ok) is not counted, it never counts as evidence either way.
Exit 0 = final (SHIP, DROP, GRAY), 3 = more rounds can help (WEAK), 4 = INVALID, 5 = ERROR: no readable runs (no ab.txt, no fig- block, a gating or control figure with no block at all, or runs that carry conv_ctl_us while arms.txt names json_list_us); never WEAK, never a verdict."""
import re, sys
out = sys.argv[1]
def rd(f):
    try: return open(f, errors="replace").read()
    except OSError: return ""
txt = rd(out + "/ab.txt"); arms = rd(out + "/arms.txt")
GATING = [("doc3", "doc_to_dict_us"), ("doc12", "doc_to_dict_us"), ("iter100", "iter_dict_us"), ("iter10000", "iter_dict_us")]
UNITS = ["doc3", "doc12", "iter100", "iter10000"]
INFO = {"doc3": ["result_to_dict_us", "names_us"], "doc12": ["result_to_dict_us", "names_us"], "iter100": ["iter_only_us"], "iter10000": ["iter_only_us"]}
WIN_UPPER, BAND = 0.90, (0.95, 1.05)
R = {}
for blk in re.split(r"^== ", txt, flags=re.M)[1:]:
    m = re.match(r"fig-(\w+?)-(\w+?)__(\w+)", blk); c = re.search(r"clean pairs (\d+)", blk); i = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", blk)
    if m: R[(m[1], m[2], m[3])] = (int(c[1]) if c else 0, tuple(float(x) for x in i.groups()) if i else None)
def g(pair, u, f): return R.get((pair, u, f), (0, None))
m = re.search(r"^control figure: (\w+)", arms, re.M); CTL = m[1] if m else "json_list_us"
CONTROLS = [(u, CTL) for u in UNITS]
def error(why):
    open(out + "/ab-score.md", "w").write(f"VERDICT: ERROR: {why}\n"); print(f"ERROR: {why}"); sys.exit(5)
seen = {k[2] for k in R}
if CTL not in ("json_list_us", "conv_ctl_us"): error(f"arms.txt names the control figure {CTL!r}, not json_list_us or conv_ctl_us")
if not R: error(f"no readable runs: {out}/ab.txt has no fig- block (no run with CHECK ok, or the runner wrote another file prefix than bv.<arm>.<unit>.<k>)")
missing = sorted({f for _, f in GATING + CONTROLS} - seen)
if missing: error(f"no block at all for {missing} (the control declared in arms.txt is {CTL}): the runs and the declared roles disagree")
if CTL == "json_list_us" and "conv_ctl_us" in seen: error("the runs carry conv_ctl_us but arms.txt names json_list_us as the control: BV_CONTROL was not recorded")
deciding = GATING + CONTROLS
need_more = any(g(p, u, f)[0] < 10 or g(p, u, f)[1] is None for p in ("BvA", "ZvA") for u, f in deciding)
aa_bad = [f"{u} {f} ZvA median {g('ZvA', u, f)[1][0]:.3f}" for u, f in deciding if g("ZvA", u, f)[1] and not BAND[0] <= g("ZvA", u, f)[1][0] <= BAND[1]]
win = {(u, f): bool(g("BvA", u, f)[1] and g("BvA", u, f)[1][2] < WIN_UPPER) for u, f in GATING}
worse = {(u, f): bool(g("BvA", u, f)[1] and g("BvA", u, f)[1][1] > 1.0) for u, f in GATING}
ctrl_ok = {(u, f): bool(g("BvA", u, f)[1] and BAND[0] <= g("BvA", u, f)[1][0] <= BAND[1]) for u, f in CONTROLS}
if need_more: verdict = "WEAK: fewer than 10 clean pairs on a deciding figure; more rounds or a rerun, never report"
elif aa_bad: verdict = "INVALID: the A/A control is not clean (" + "; ".join(aa_bad) + "): rerun, report nothing"
elif any(worse.values()): verdict = "DROP: " + ", ".join(f"{u} {f}" for (u, f), w in worse.items() if w) + " got slower (CI lower end > 1.00)"
elif all(win.values()) and all(ctrl_ok.values()): verdict = f"SHIP: every gating interval is below 0.90 and every {CTL} control median is within [0.95, 1.05]"
else:
    why = [f"{u} {f} CI upper end not below {WIN_UPPER:.2f}" for (u, f), w in win.items() if not w] + [f"{u} {f} control median outside [0.95, 1.05]" for (u, f), w in ctrl_ok.items() if not w]
    verdict = "GRAY: " + "; ".join(why) + " (no speed claim, report the intervals)"
fmt = lambda ci: "%.3f [%.3f, %.3f]" % ci if ci else "-"
with open(out + "/ab-score.md", "w") as o:
    o.write("| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |\n|---|---|---|---|---|---|\n")
    for u in UNITS:
        for f, role in [(f, "gating") for uu, f in GATING if uu == u] + [(CTL, "control")] + ([("json_list_us", "info")] if CTL != "json_list_us" else []) + [(x, "info") for x in INFO[u]]:
            n, ci = g("BvA", u, f); zn, zc = g("ZvA", u, f)
            o.write(f"| {u} | {f} | {role} | {n} | {fmt(ci)} | {fmt(zc)} (n {zn}) |\n")
    o.write(f"\ngating wins (upper < {WIN_UPPER:.2f}): {win}; gating worse (lower > 1.00): {worse}; control median within {BAND}: {ctrl_ok}; A/A out of band: {aa_bad}\nVERDICT: {verdict}\n{'WEAK' if need_more else 'ok'}\n")
print(verdict); sys.exit(3 if need_more else 4 if aa_bad else 0)
