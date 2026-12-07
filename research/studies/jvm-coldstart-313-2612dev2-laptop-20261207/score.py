#!/usr/bin/env python3
"""score.py STUDY OUTDIR: the verdicts of PREREG.md, written before any timed run. STUDY: smoke or main.

A round's value of a figure for an arm is the median of that arm's KIT_REPS fresh processes of the round. Per pair (plan.PAIRS) and figure the ratio compared / reference comes
from ab.py (round 0 dropped, throttle and start-temperature pair rules, the laptop interference log, the median of the per-round ratios with a 95% bootstrap interval), next to
the pair's A/A control. Below 1.00 the compared arm is faster (time) or smaller (memory). Verdicts, as in the #317 style: WIN (upper end below 0.90), NO CHANGE (the whole interval
inside 0.97 to 1.03), WORSE (lower end above 1.10), GRAY (anything in between). Writes OUTDIR/verdict.json and ab.txt. Exit 0 when every gating figure is read, else 3.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan  # noqa: E402
import scorelib as L  # noqa: E402
from scorelib import fmt  # noqa: E402

WIN, WORSE = 0.90, 1.10


def classify(x):
    if x["hi"] < WIN:
        return "WIN"
    if L.BAND[0] <= x["lo"] and x["hi"] <= L.BAND[1]:
        return "NO CHANGE"
    if x["lo"] > WORSE:
        return "WORSE"
    return "GRAY"


s = L.Study(sys.argv[1], sys.argv[2], plan.units(sys.argv[1]), plan.reps)
figures, weak_units = {}, []
unit = plan.UNITS[0]
print(f"# Cold start of the JVM wheel: {s.study}\n")
print("Ratio = compared arm / reference arm, median of the per-round ratios [95% interval]; below 1 the compared arm is faster or smaller. Each round's value is the median of "
      f"{plan.reps(unit)} fresh processes. Round 0 is dropped by ab.py. WIN = upper end below {WIN:.2f}; NO CHANGE = the interval inside [{L.BAND[0]}, {L.BAND[1]}]; WORSE = lower end above "
      f"{WORSE:.2f}; GRAY = anything in between. A figure is read only if its A/A control is clean (interval inside the band) or, for WIN and WORSE, the interval lies wholly outside the A/A interval.")
print("\n| pair | figure | gate | clean pairs | ratio [95% CI] | verdict | A/A control [95% CI] | why not read |\n|---|---|---|---|---|---|---|---|")
unit_bad = s.checks(unit) if not s.smoke else []
names = [n for n in plan.GATE + plan.REPORTED if n in s.names(unit)]
for pair, (ref, oth, aref, aoth, gating_pair) in plan.PAIRS.items():
    for name in sorted(set(names) | set(plan.GATE), key=lambda n: (n not in plan.GATE, n)):
        key, gating = f"{pair}/{name}", gating_pair and name in plan.GATE and not s.smoke
        nj, aa = s.ab(unit, name, ref, oth), s.ab(unit, name, aref, aoth)
        reasons, verdict, noisy_aa = [], "WEAK", False
        if nj is not None and nj["med"] is None:
            nj = {"pairs": nj["pairs"], "med": None, "lo": None, "hi": None, "collision": nj["collision"]}
        if nj is None or nj["med"] is None:
            reasons.append("no pairs" if nj is None else f"{nj['pairs']} clean pairs")
        else:
            aa_pairs = aa["pairs"] if aa and aa["med"] is not None else 0
            if nj["pairs"] < L.MIN_PAIRS:
                reasons.append(f"{nj['pairs']} clean pairs")
            wide = (nj["hi"] - nj["lo"]) > L.MAX_WIDTH * nj["med"] if nj["med"] else False
            if wide:
                reasons.append("interval wider than 0.10 x median (more rounds are added up to the cap)")
            if aa_pairs < L.MIN_PAIRS:
                reasons.append("A/A has fewer than 12 clean pairs")
            aa_clean = aa_pairs >= L.MIN_PAIRS and L.BAND[0] <= aa["lo"] and aa["hi"] <= L.BAND[1]
            claim = classify(nj)
            if nj["collision"] or (aa and aa["collision"]):
                verdict = "INVALID (another timed job overlapped)"
            elif nj["pairs"] < L.MIN_PAIRS:
                verdict = "WEAK"
            elif aa_pairs < L.MIN_PAIRS:
                verdict = "INVALID (A/A)"
            elif not aa_clean and (claim in ("NO CHANGE", "GRAY") or not (nj["hi"] < aa["lo"] or nj["lo"] > aa["hi"])):
                verdict, noisy_aa = "NOT READ (A/A noisy)", True
                reasons.append("the A/A control is not clean and the interval does not lie wholly outside it")
            else:
                verdict = claim
            if gating and (wide or noisy_aa or aa_pairs < L.MIN_PAIRS or nj["pairs"] < L.MIN_PAIRS):  # noisy_aa: amendment of 2026-12-07, more rounds while an A/A control is noisy, up to KIT_MAXR
                weak_units.append(unit)
        if unit_bad:
            verdict = "INVALID (the unit's checks)"
        if s.smoke:
            verdict = "not read (rehearsal)"
        elif not L.FINAL:
            verdict = "NOT READ (partial)"
        figures[key] = {"verdict": verdict, "gating": gating, "reasons": reasons, "ratio": nj, "aa": aa}
        shown = L.FINAL and not s.smoke
        print(f"| {pair} | {name} | {'yes' if gating else ''} | {nj['pairs'] if nj else 0} | " + (f"{nj['med']:.3f} [{nj['lo']:.3f}, {nj['hi']:.3f}]" if shown and nj and nj["med"] else "-")
              + f" | {verdict} | " + (f"{aa['med']:.3f} [{aa['lo']:.3f}, {aa['hi']:.3f}]" if shown and aa and aa["med"] is not None else "-") + f" | {'; '.join(reasons) if gating else ''} |")

FIGS = ("import_s", "open_s", "first_query_s", "q02_s", "q05_s", "q10_s", "q20_s", "q_med_s", "ready_s", "close_s", "total_s", "rss_import_mib", "rss_open_mib", "rssanon_open_mib",
        "rssfile_open_mib", "pss_open_mib", "rss_q20_mib", "rssanon_q20_mib", "rss_idle_mib", "rssanon_idle_mib", "pss_idle_mib", "peak_rss_mib", "cds_rss_mib", "cds_pss_mib")
arms = plan.ARM_ORDER
print("\n## What a user pays: median over the rounds after 0 (absolute; seconds and MiB; descriptive)\n\n| figure | " + " | ".join(f"{a}" for a in arms) + " |\n|---|" + "---|" * len(arms))
for name in FIGS:
    row = [s.level(unit, name, a) for a in arms]
    if any(v is not None for v in row):
        print(f"| {name} | " + " | ".join(fmt(v) for v in row) + " |")
print("\nArms: " + "; ".join(f"{a} = {v[3]}" for a, v in plan.ARMS.items()))
print("\n## Class-data-sharing archive evidence: runs with a .jsa file mapped / good runs, per arm\n\n| arm | runs mapped / runs | archive resident MiB (median) |\n|---|---|---|")
for a in arms:
    rs = [r for r in s.good if r["arm"] == a]
    print(f"| {a} | {sum(bool(r['values'].get('cds_mapped')) for r in rs)} / {len(rs)} | {fmt(s.level(unit, 'cds_rss_mib', a))} |")
print("\n## Differences in absolute terms (compared minus reference, median over the rounds after 0; descriptive)\n\n| pair | figure | reference | compared | difference |\n|---|---|---|---|---|")
for pair, (ref, oth, _, _, _) in plan.PAIRS.items():
    for name in ("first_query_s", "q10_s", "q20_s", "open_s", "rss_open_mib", "rssanon_open_mib", "rss_idle_mib", "pss_idle_mib", "peak_rss_mib"):
        r, c = s.level(unit, name, ref), s.level(unit, name, oth)
        if r is not None and c is not None:
            print(f"| {pair} | {name} | {fmt(r)} | {fmt(c)} | {fmt(c - r)} |")
sys.exit(s.finish(figures, weak_units, {"pairs": {k: v for k, v in plan.PAIRS.items()}}))
