#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-crossings-concurrency-ab-laptop-20261104 study (this folder) is finished. score.py OUT: reads OUT/ab.txt (ab.py blocks `== fig-<pair>-<figure>`, from run_ab.sh), applies the PRE-REGISTERED RULE of README.md (DECISIONS #240), writes OUT/ab-score.md.
Exit 0 = final (SHIP / DROP / GRAY / INVALID are decided here; a WEAK result at the cap is decided by run_ab.sh), 3 = more rounds can help (a gating figure, the guard or the control has < 10 clean pairs or a BvA interval wider than WIDTH).
The numbers below are the README's numbers, nothing else: WIN = BvA upper end < 0.98; REGRESSION = BvA lower end > 1.03; CONTROL BAND = median in [0.97, 1.03]; WIDTH = 0.06; clean A/A = the ZvA intervals of the three deciding figures contain 1.00.
Every figure is lower-is-better (us per operation): BvA = B/A (< 1: the PR is faster), ZvA = Z/A (A/A control, expect 1)."""
import re, sys
out = sys.argv[1]; txt = open(out + "/ab.txt", errors="replace").read()
GATE, GUARD, CTRL = "cut_t2_us", "cut_t1_us", "d1_t2_us"                 # gating (headline), guard (single-thread latency, one-sided), control (the D-1 workload)
INFO = ["cut_t2_rd_us", "cut_t2_wr_us", "d1_t2_rd_us", "d1_t2_wr_us"]; DECIDING = [GATE, GUARD, CTRL]; ALL = DECIDING + INFO
WIN, REGR, BAND, WIDTH = 0.98, 1.03, (0.97, 1.03), 0.06
R = {}
for blk in re.split(r"^== ", txt, flags=re.M)[1:]:
    m = re.match(r"fig-(\w+?)-(\w+)", blk); c = re.search(r"clean pairs (\d+)", blk); i = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", blk)
    if m: R[(m[1], m[2])] = (int(c[1]) if c else 0, tuple(float(x) for x in i.groups()) if i else None)
def g(pair, f): return R.get((pair, f), (0, None))
need_more = False
for pair in ("BvA", "ZvA"):
    for f in DECIDING:
        n, ci = g(pair, f)
        if n < 10 or ci is None or (pair == "BvA" and ci[2] - ci[1] > WIDTH): need_more = True
aa_in = lambda f: bool(g("ZvA", f)[1] and g("ZvA", f)[1][1] <= 1.0 <= g("ZvA", f)[1][2])
aa_clean = all(aa_in(f) for f in DECIDING)
gci, kci, cci = g("BvA", GATE)[1], g("BvA", GUARD)[1], g("BvA", CTRL)[1]
gate_win = bool(gci and gci[2] < WIN)
regress = [f for f, ci in ((GATE, gci), (GUARD, kci)) if ci and ci[1] > REGR]
guard_ok = bool(kci and kci[1] <= REGR)
ctrl_in = bool(cci and BAND[0] <= cci[0] <= BAND[1])
if need_more: verdict = "WEAK: rerun (a deciding figure has < 10 clean pairs or a BvA interval wider than 0.06); never report"
elif not aa_clean: verdict = "INVALID: the A/A control is not clean; rerun, report nothing"
elif regress: verdict = "DROP: regression on " + ", ".join(regress) + " (no concurrency claim for PR 214)"
elif gate_win and guard_ok and ctrl_in: verdict = "SHIP: PR 214's read cuts lower the cost of the mixed window at 2 threads (claim allowed, with the interval)"
else:
    why = []
    if not gate_win: why.append(f"{GATE} upper end not below {WIN}")
    if not ctrl_in: why.append(f"control {CTRL} median outside [{BAND[0]}, {BAND[1]}]")
    if not guard_ok: why.append(f"guard {GUARD} lower end above {REGR}")
    verdict = "GRAY: " + "; ".join(why) + " (README: the first GRAY gets ONE confirmatory rerun OUT=ab_confirm with identical arms, pins and rule, and that rerun is final; no speed claim either way)"
fmt = lambda ci: "%.3f [%.3f, %.3f]" % ci if ci else "-"
with open(out + "/ab-score.md", "w") as o:
    o.write("| figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] |\n|---|---|---|---|---|\n")
    for f in ALL:
        n, ci = g("BvA", f); zn, zc = g("ZvA", f); role = {GATE: "gating", GUARD: "guard", CTRL: "control"}.get(f, "info")
        o.write(f"| {f} | {role} | {n} | {fmt(ci)} | {fmt(zc)} (n {zn}) |\n")
    o.write(f"\nA/A clean: {aa_clean}; gating win (upper < {WIN}): {gate_win}; guard not worse (lower <= {REGR}): {guard_ok}; control median in band: {ctrl_in}; regressions: {regress or 'none'}\nVERDICT: {verdict}\n{'WEAK' if need_more else 'ok'}\n")
print(verdict); sys.exit(3 if need_more else 0)
