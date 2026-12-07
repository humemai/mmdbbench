#!/usr/bin/env python3
"""REMOVE WHEN: the bindings-post1-glue-ab-laptop study (README.md here) is finished.
estimate.py [G]: the timed-hour ESTIMATE of README section 10, by arithmetic from the table below (nothing measured). Run: uv run --no-project python -I estimate.py
P = seconds of one process = fixed cost (uv start and imports 2-3 s, database create, isolate or JVM start, digest, teardown: about 12 s native, 14 s JVM) + 1.5 x the measured-window wall of the ingest profile
(repros/bindings-ingest-profile-20261109/results/score.txt, 4 cores; x1.5 for the 2 timed cores, a guess) + the warm-up call(s) + untimed data generation. Read-path and row-operation units are sized from the readpath profile (100k 0.22 s, 1M 2.1 s per call, 4 cores)
and from an assumed 150 microseconds per created or updated record. G = night_arm_gate and start-temperature cool-down per arm run (default 25 s; the result-transport study's wall was about twice its model, so G is the least certain input)."""
import sys

G = float(sys.argv[1]) if len(sys.argv) > 1 else 25.0
# unit: (brief figure group, P seconds per process, arms, kind)  kind: main = rounds 0..12 (planned), info = rounds 0..6
U = {
    "n_li_par": ("1", 23, 3, "main"), "n_li_date": ("1", 24, 3, "main"), "n_li_seq": ("1", 18, 2, "main"),
    "j_li_par": ("2", 19, 3, "main"), "j_li_num": ("2", 17, 2, "main"),
    "n_vtx_cv": ("3", 20, 2, "main"), "n_vtx_df": ("3", 24, 2, "main"), "j_vtx_cv": ("3", 24, 2, "main"), "j_vtx_df": ("3", 28, 2, "main"),
    "j_li_impar": ("4", 23, 2, "info"),
    "n_rowops": ("5", 28, 3, "main"),
    "n_read": ("6", 52, 2, "info"), "j_read": ("6", 55, 2, "info"),
}
ROUNDS = {"main": 13, "info": 7}
CAP_MAIN = 15   # rounds 0..14 when a gating or control figure stays WEAK (one top-up step of 2)


def hours(g, cap=False):
    tot, per = 0.0, {}
    for u, (grp, p, arms, kind) in U.items():
        r = (CAP_MAIN if cap and kind == "main" else ROUNDS[kind])
        h = r * arms * (p + g) / 3600.0
        per[u] = h
        tot += h
    return tot, per


if __name__ == "__main__":
    tot, per = hours(G)
    print(f"| unit | figure group of the brief | seconds per process (P) | arms | rounds | hours (G = {G:g} s per arm run) |")
    print("|---|---|---|---|---|---|")
    for u, (grp, p, arms, kind) in U.items():
        print(f"| `{u}` | {grp} | {p} | {arms} | {ROUNDS[kind]} | {per[u]:.2f} |")
    by = {}
    for u, (grp, p, arms, kind) in U.items():
        by[grp] = by.get(grp, 0.0) + per[u]
    print("")
    print("| figure group | hours |")
    print("|---|---|")
    for grp in sorted(by):
        print(f"| {grp} | {by[grp]:.2f} |")
    print("")
    for g in (15.0, G, 40.0):
        t, _ = hours(g)
        c, _ = hours(g, cap=True)
        print(f"G = {g:g} s: planned total {t:.2f} h, at the cap (main rounds 0..{CAP_MAIN - 1}) {c:.2f} h")
