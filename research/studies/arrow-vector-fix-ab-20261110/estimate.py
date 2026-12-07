#!/usr/bin/env python3
"""REMOVE WHEN: the arrow-vector-fix-ab study (README.md here) is finished.
estimate.py [PROBE_AB_DIR]: the timed-hour ESTIMATE of README section 11, by arithmetic on the recorded timings of the matched-durability PROBE (its ab/ab/*.meta files: t0 and t1 of every arm run, written by run_ab.sh; read-only).
Nothing of this study is measured. Run: uv run --no-project python -I estimate.py
Method. Sort the probe's arm runs by t0. P = t1 - t0 = the wall of one process (uv start, imports, JVM start, the four shapes, teardown). The cycle of run i = t0 of the next run - t0 of run i = P plus the night gate, the cool-down, the lock hand-over and, at the end of a unit or a round,
whatever the runner did between units. A cycle above PAUSE_S (600 s) is a pause (the quiet flag, a lost lock, a restart) and is counted separately, not averaged. Three cycle figures are printed: the median cycle of the on and off runs, their mean cycle without pauses,
and the WHOLE span of the probe (first t0 to last t1) divided by its number of runs, which includes every pause, the as-shipped units and the score.py passes between top-ups. Hours = number of arm runs x cycle.
This study: 2 units x 3 arms (A, B, Z) = 6 arm runs per round; planned rounds 0..12 = 13 rounds = 78 runs; at the cap (MAXR=24, rounds 0..24) = 25 rounds = 150 runs. The fix arm B may need less wall than the probe's candidate arm on the vector shapes (less Python
conversion); that is NOT credited here. The probe's own model (estimate.py there) gave 1.83 h at its cap of 120 runs; the probe really took 3.5 h, so the model of the probe is not used."""
import glob
import os
import statistics
import sys

H = os.path.dirname(os.path.abspath(__file__))
PROBE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(H, "../arrow-vertex-durability-matched-20261110/ab/ab")
PAUSE_S = 600.0
ARMS_PER_ROUND, ROUNDS, CAP_ROUNDS = 6, 13, 25
MATCHED = ("j_dur_on", "j_dur_off")


def load(d):
    runs = []
    for p in glob.glob(os.path.join(d, "*.meta")):
        unit, arm, k = os.path.basename(p)[:-5].split(".")
        with open(p) as fh:
            txt = fh.read()
        import json
        m = json.loads(txt)
        runs.append((float(m["t0"]), float(m["t1"]), unit, arm, int(k)))
    return sorted(runs)


def figures(runs):
    cyc = [(runs[i + 1][0] - runs[i][0], runs[i][2]) for i in range(len(runs) - 1)]
    on = [c for c, u in cyc if u in MATCHED]
    steady = [c for c in on if c <= PAUSE_S]
    pauses = [c for c, _ in cyc if c > PAUSE_S]
    wall = [r[1] - r[0] for r in runs if r[2] in MATCHED]
    span = (runs[-1][1] - runs[0][0]) / len(runs)
    return {"n": len(runs), "n_matched": len(on) + 1, "p_med": statistics.median(wall), "cyc_med": statistics.median(on), "cyc_mean": statistics.mean(steady), "span": span,
            "pauses": len(pauses), "pause_h": sum(pauses) / 3600.0, "span_h": (runs[-1][1] - runs[0][0]) / 3600.0}


def main():
    runs = load(PROBE)
    if len(runs) < 20:
        sys.exit(f"estimate.py: only {len(runs)} runs in {PROBE}")
    f = figures(runs)
    print(f"Basis (ESTIMATE, arithmetic on the probe's recorded timings, read from `{os.path.relpath(PROBE, H)}`): {f['n']} arm runs over {f['span_h']:.2f} h; median process wall of the on and off runs P = {f['p_med']:.1f} s; "
          f"median cycle of those runs {f['cyc_med']:.1f} s, mean cycle without pauses {f['cyc_mean']:.1f} s, whole-span cycle {f['span']:.1f} s per arm run; pauses above {PAUSE_S:g} s: {f['pauses']} ({f['pause_h']:.2f} h).")
    print("")
    print("| cycle used | seconds per arm run | planned (13 rounds, 78 runs) hours | at the cap (25 rounds, 150 runs) hours |")
    print("|---|---|---|---|")
    for label, c in (("median of the on and off runs", f["cyc_med"]), ("mean without pauses", f["cyc_mean"]), ("whole span of the probe (every pause included)", f["span"])):
        print(f"| {label} | {c:.1f} | {ROUNDS * ARMS_PER_ROUND * c / 3600.0:.2f} | {CAP_ROUNDS * ARMS_PER_ROUND * c / 3600.0:.2f} |")


main()
