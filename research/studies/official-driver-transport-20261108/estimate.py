#!/usr/bin/env python3
"""REMOVE WHEN: the study (README.md here) is reported or dropped. estimate.py: the run-time ESTIMATE of this study, printed (never typed into the README by hand): `uv run --no-project python -I estimate.py > estimate.out`.
Source: the MEASURED round times of the old study's native rerun (../official-driver-protocol-20261107/ab-native-r2/ab/*.meta: t0 and t1 of every client run, taken after the arm gate), 17 rounds of 9 arms at CALLS=2000 WARM=500, the same
knobs this study uses. Model: round time = sum of the arms' median run seconds + (arms - 1) x the mean gap between two runs of a round (arm gate, lock, cgroup reads) + the mean gap between two rounds (cpuset moves,
sleep 5, lock hand-over). ASSUMPTION, stated: arm T costs as much per run as arm X (an upper bound: http.client is the lighter path; the dry run replaces this estimate)."""
import glob
import json
import os
import statistics as st

H = os.path.dirname(os.path.abspath(__file__))
OLD = os.path.join(H, "..", "official-driver-protocol-20261107", "ab-native-r2", "ab")
runs = {}
for m in glob.glob(OLD + "/*.meta"):
    p = os.path.basename(m)[:-5].split(".")
    if len(p) == 2 and p[1].isdigit():
        d = json.load(open(m))
        runs[(p[0], int(p[1]))] = (d["t0"], d["t1"])
rounds = sorted({k for _, k in runs})
dur = {}
for (a, k), (t0, t1) in runs.items():
    dur.setdefault(a, []).append(t1 - t0)
g_in, g_out, spans = [], [], []
for k in rounds:
    r = sorted(v for (a, kk), v in runs.items() if kk == k)
    g_in += [r[i + 1][0] - r[i][1] for i in range(len(r) - 1)]
    spans.append(r[-1][1] - r[0][0])
    if k + 1 in rounds:
        nxt = min(v[0] for (a, kk), v in runs.items() if kk == k + 1)
        g_out.append(nxt - r[-1][1])
med = {a: st.median(v) for a, v in dur.items()}
gi, go = st.mean(g_in), st.mean(g_out)   # means, not medians: the gaps hold lock waits and cool-downs (heavy tail), and a total is a sum (the first version used medians and under-predicted the old run by 23 percent)
total_meas = max(t1 for _, t1 in runs.values()) - min(t0 for t0, _ in runs.values())
print("measured, old native rerun (ab-native-r2): %d runs, %d rounds, arms %s" % (len(runs), len(rounds), " ".join(sorted(med))))
print("  median run seconds per arm: " + ", ".join("%s %.1f" % (a, med[a]) for a in sorted(med)))
print("  mean gap between runs of a round %.1f s, mean gap between rounds %.1f s, mean round span %.1f min, whole run %.2f h" % (gi, go, st.mean(spans) / 60, total_meas / 3600))
full = sum(med.values()) + (len(med) - 1) * gi + go
print("  model check on the old 9 arms: round %.1f min x %d rounds = %.2f h against measured %.2f h" % (full / 60, len(rounds), full * len(rounds) / 3600, total_meas / 3600))
arms = {"L": med["L"], "X": med["X"], "T": med["X"], "Z": med["Z"]}
rnd = sum(arms.values()) + (len(arms) - 1) * gi + go
SETUP_H = 0.10   # container start, data load (setup_data.py), envcheck of the four environments: ASSUMED, as the old estimate.py
typ, cap = 13 * rnd / 3600 + SETUP_H, 21 * rnd / 3600 + SETUP_H
print("ESTIMATE, this study (arms L X T Z, T assumed = X per run, CALLS=2000 WARM=500, native only):")
print("  unit-round %.1f min (runs %s s + %d gaps of %.0f s + %.0f s between rounds)" % (rnd / 60, "/".join("%.0f" % v for v in arms.values()), len(arms) - 1, gi, go))
print("  real line, rounds 0..12 (13 unit-rounds): about %.1f h typical" % typ)
print("  real line at the cap (rounds 0..20, only for WEAK): about %.1f h" % cap)
print("  dry line (2 unit-rounds at CALLS=200 WARM=50, upper bound = full-size rounds): at most %.0f min, plus the same start-up" % ((2 * rnd / 3600 + SETUP_H) * 60))
print("  range: x0.7 .. x1.5 of typical for run seconds and gate waits (the old study's own band); the dry run replaces all of this")
