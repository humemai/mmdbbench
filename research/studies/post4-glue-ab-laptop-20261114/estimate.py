#!/usr/bin/env python3
"""REMOVE WHEN: the post4-glue-ab-laptop study (README.md here) is finished.
estimate.py [G]: the timed-hour ESTIMATE of README section 6, by arithmetic from the post3 study's own logged durations (nothing is run here). Run: uv run --no-project --python 3.12 python -I estimate.py
MEASURED, read from ../post3-glue-ab-laptop-20261114/gate2/ab/*.meta (the release-gate run, 8 units, every run's t0 and t1): the median seconds of one process per post3 unit, and G = the median gap between the end of one run and the start of the
next (gates, cool-downs, scoring; robust to pauses). CALIBRATION: CAL = median over the post3 units of measured / modelled seconds, where the modelled seconds are the post3 estimate's P column (its assumed per-operation costs). ASSUMED: the seconds of one
post4 process (P_ASSUMED below, from the figure windows of post4_ab.py at full scale and the setup loads, on the same per-operation assumptions as the post3 model), multiplied by CAL. j_ctl is the same figure as in post3 and takes its measured median directly.
The dry run (dry.sh) prints the real per-process seconds at smoke scale; replace P_ASSUMED with measured full-scale seconds after the A/A study (`OUT=aa`)."""
import glob
import json
import os
import statistics
import sys

H = os.path.dirname(os.path.abspath(__file__))
GATE2 = os.path.join(H, "../post3-glue-ab-laptop-20261114/gate2/ab")
P3_MODEL = {"j_rd_plain": 24, "j_rd_tagged": 30, "j_ins_ts": 20, "j_ctl": 7.5, "n_tx": 7, "n_upd": 9, "n_vec": 7, "n_ctl": 5}   # the post3 estimate's P column (assumed seconds)
P_ASSUMED = {"n_g_l1": 14, "j_g_l1": 16, "n_g_l2": 14, "j_g_l2": 15, "n_g_e2": 20, "j_g_e2": 22, "n_g_l3": 22, "j_g_l3": 24, "n_gb": 25, "j_gb": 22, "n_col": 18, "j_col": 20, "n_sv": 8, "j_sv": 9,
             "n_count": 7, "n_async": 20, "n_rep": 14, "n_vidx": 40, "j_im": 25, "j_rid": 20, "j_ne": 10, "j_ctl": None}
CAND_UNITS = {389: "n_count n_g_l1", 390: "n_gb n_g_l1 n_g_l2 n_g_e2 n_g_l3", 391: "j_gb j_g_l2 j_g_e2 j_g_l3", 392: "j_im j_g_l1", 393: "n_async n_g_l1", 394: "n_col j_col n_g_l1", 395: "j_rid j_g_l1 j_g_l2", 396: "j_ne j_g_l2",
              397: "n_rep n_g_l1 n_g_l2 n_g_l3 n_sv", 398: "n_vidx n_g_l3 n_g_l1"}   # keep equal to get_candidate.sh
PLANNED, CAP = 13, 21   # rounds 0..12 planned; rounds 0..20 at the cap (the post3 gate rule: +2 rounds while a gating figure is WEAK, cap 20)
PROBE_S = 8.0           # one probe process (smoke scale, one arm), ASSUMED; two per unit


def measured():
    per, runs = {}, []
    for m in sorted(glob.glob(GATE2 + "/*.meta")):
        j = json.load(open(m))
        p = os.path.basename(m).split(".")
        per.setdefault(p[0], []).append(j["t1"] - j["t0"])
        runs.append((j["t0"], j["t1"]))
    runs.sort()
    gaps = [b[0] - a[1] for a, b in zip(runs, runs[1:]) if 0 <= b[0] - a[1] < 600]
    return {u: statistics.median(v) for u, v in per.items()}, statistics.median(gaps), len(runs)


def main():
    fig = {}
    for line in open(os.path.join(H, "figures.tsv")).read().splitlines():
        u = line.split("\t")[1]
        fig[u] = fig.get(u, 0) + 1
    meas, g_meas, n_runs = measured()
    cal = statistics.median(meas[u] / P3_MODEL[u] for u in P3_MODEL if u in meas)
    G = float(sys.argv[1]) if len(sys.argv) > 1 else g_meas
    PA = {u: (meas["j_ctl"] if v is None else float(v)) for u, v in P_ASSUMED.items()}          # as assumed (the upper figure)
    PC = {u: (meas["j_ctl"] if v is None else v * cal) for u, v in P_ASSUMED.items()}           # the same, scaled by the post3 calibration (the lower figure)
    assert set(PA) == set(fig), set(PA) ^ set(fig)
    h = lambda P, us, g, r=PLANNED: sum(r * 3 * (P[u] + g) / 3600 for u in us)   # noqa: E731
    print(f"post3 gate2: {n_runs} runs, median process seconds per unit {', '.join(f'{u} {s:.1f}' for u, s in sorted(meas.items()))}")
    print(f"G (median gap between runs) = {g_meas:.1f} s measured; used here G = {G:.1f} s; CAL (measured / modelled P of the post3 units) = {cal:.2f} (the post3 model was about {1 / cal:.1f}x too high; the assumed P below were written independently of that model, so both figures are printed)")
    print("")
    print(f"| unit | figures | assumed P (s) | calibrated P (s) | arms | rounds | hours, assumed P | hours, calibrated P (G = {G:.1f} s) |")
    print("|---|---|---|---|---|---|---|---|")
    for u in PA:
        print(f"| `{u}` | {fig[u]} | {'measured' if P_ASSUMED[u] is None else P_ASSUMED[u]} | {PC[u]:.1f} | 3 | {PLANNED} | {h(PA, [u], G):.2f} | {h(PC, [u], G):.2f} |")
    allu = list(PA)
    print("")
    print(f"integration (all {len(PA)} units, {sum(fig.values())} figures, {PLANNED * 3 * len(PA)} runs planned), planned rounds 0..{PLANNED - 1}: {h(PC, allu, G):.2f} h (calibrated P) to {h(PA, allu, G):.2f} h (assumed P); at the cap, rounds 0..{CAP - 1}: {h(PC, allu, G, CAP):.2f} h to {h(PA, allu, G, CAP):.2f} h; plus the probes {len(PA) * 2 * PROBE_S / 3600:.2f} h")
    for g in (5.0, 10.0, 30.0):
        print(f"  sensitivity G = {g:g} s (planned / at the cap): calibrated P {h(PC, allu, g):.2f} / {h(PC, allu, g, CAP):.2f} h, assumed P {h(PA, allu, g):.2f} / {h(PA, allu, g, CAP):.2f} h")
    print("the A/A study (`OUT=aa`, the same units, B = the released tree): the same hours as the integration run")
    print("")
    print("| candidate PR | units | figures | hours planned (calibrated P to assumed P) | hours at the cap |")
    print("|---|---|---|---|---|")
    for pr, us in CAND_UNITS.items():
        us = us.split()
        print(f"| #{pr} | {' '.join(us)} | {sum(fig[u] for u in us)} | {h(PC, us, G):.2f} to {h(PA, us, G):.2f} | {h(PC, us, G, CAP):.2f} to {h(PA, us, G, CAP):.2f} |")
    print(f"\ncanary-only run (`GLUE_CANARY_ONLY=1`, n_g_l1 alone, 6 rounds, 3 arms, plus its 2 probes): {6 * 3 * (PC['n_g_l1'] + G) / 60 + 2 * PROBE_S / 60:.1f} min (calibrated P) to {6 * 3 * (PA['n_g_l1'] + G) / 60 + 2 * PROBE_S / 60:.1f} min (assumed P)")
    lo = sum(h(PC, us.split(), G) for us in CAND_UNITS.values())
    hi = sum(h(PA, us.split(), G) for us in CAND_UNITS.values())
    print(f"\nall ten per-candidate runs together: {lo:.2f} to {hi:.2f} h planned, {lo * CAP / PLANNED:.2f} to {hi * CAP / PLANNED:.2f} h at the cap (several units repeat across candidates)")


if __name__ == "__main__":
    main()
