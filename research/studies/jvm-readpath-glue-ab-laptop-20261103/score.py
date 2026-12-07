#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-readpath-glue-ab-laptop-20261103 study (this folder) is finished. Copied from ../jvm-readpath-glue-ab-laptop-20261025/score.py; the only change is count_us in POINT (README, amendment 2026-11-03). score.py OUT: reads OUT/ab.txt (ab.py blocks `== fig-<pair>-<figure>`, from run_ab.sh), applies the PRE-REGISTERED RULE of README.md, writes OUT/ab-score.md.
Exit 0 = final (ship / ship without the transaction commit / do not ship / inconclusive at the cap is decided by run_ab.sh), 3 = more rounds can help (a figure has < 10 clean pairs or a BvA interval wider than 0.10).
The rule is README.md's; the numbers here are its numbers: WIN = BvA upper end < 0.95; REGRESSION = BvA lower end > 1.03; clean A/A = the ZvA intervals of the 5 deciding figures contain 1.00 and at most one other ZvA interval excludes it."""
import re, sys
out = sys.argv[1]; txt = open(out + "/ab.txt", errors="replace").read()
POINT = ["lookup_by_key_us", "select_one_us", "count_us", "docget_us"]; TX = "tx_us"; OTHER = ["select_first_us", "mixed_us_per_op"]; ALL = POINT + [TX] + OTHER
R = {}
for blk in re.split(r"^== ", txt, flags=re.M)[1:]:
    m = re.match(r"fig-(\w+?)-(\w+)", blk); c = re.search(r"clean pairs (\d+)", blk); i = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", blk)
    if m: R[(m[1], m[2])] = (int(c[1]) if c else 0, tuple(float(x) for x in i.groups()) if i else None)
def g(pair, f): return R.get((pair, f), (0, None))
need_more, lines = False, []
for pair in ("BvA", "ZvA"):
    for f in ALL:
        n, ci = g(pair, f)
        if n < 10 or ci is None or (pair == "BvA" and ci[2] - ci[1] > 0.10): need_more = True
wins, regress = {}, []
for f in ALL:
    n, ci = g("BvA", f); wins[f] = bool(ci and ci[2] < 0.95)
    if ci and ci[1] > 1.03: regress.append(f)
aa_in = lambda f: bool(g("ZvA", f)[1] and g("ZvA", f)[1][1] <= 1.0 <= g("ZvA", f)[1][2])
aa_clean = all(aa_in(f) for f in POINT + [TX]) and sum(1 for f in OTHER if not aa_in(f)) <= 1
point_win, tx_win = all(wins[f] for f in POINT), wins[TX]
if need_more: verdict = "WEAK: rerun (a figure has < 10 clean pairs or a BvA interval wider than 0.10); never report"
elif not aa_clean: verdict = "INCONCLUSIVE: the A/A control is not clean; rerun, report nothing"
elif regress: verdict = "DO NOT SHIP: regression on " + ", ".join(regress)
elif point_win and tx_win: verdict = "SHIP the PR"
elif point_win: verdict = "SHIP WITHOUT the transaction commit (point reads win, transactions do not): the owner decides"
else: verdict = "DO NOT SHIP: no point-read win (" + ", ".join(f for f in POINT if not wins[f]) + ")"
with open(out + "/ab-score.md", "w") as o:
    o.write("| figure | BvA clean pairs | BvA B/A median [95% CI] | wins (upper < 0.95) | ZvA A/A median [CI] |\n|---|---|---|---|---|\n")
    for f in ALL:
        n, ci = g("BvA", f); zn, zc = g("ZvA", f)
        o.write(f"| {f} | {n} | {'%.3f [%.3f, %.3f]' % ci if ci else '-'} | {'yes' if wins[f] else 'no'} | {'%.3f [%.3f, %.3f]' % zc if zc else '-'} (n {zn}) |\n")
    o.write(f"\nA/A clean: {aa_clean}; point-read figures all win: {point_win}; transaction figure wins: {tx_win}; regressions: {regress or 'none'}\nVERDICT: {verdict}\n{'WEAK' if need_more else 'ok'}\n")
print(verdict); sys.exit(3 if need_more else 0)
