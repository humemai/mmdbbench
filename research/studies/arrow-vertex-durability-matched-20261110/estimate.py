#!/usr/bin/env python3
"""REMOVE WHEN: the arrow-vertex-durability-matched study (README.md here) is finished.
estimate.py [G]: the timed-hour ESTIMATE of README section 10, by arithmetic from the table below (nothing measured). Run: uv run --no-project python -I estimate.py
Same model as estimate.py of bindings-post1-glue-ab-laptop-20261109: P = seconds of one process = fixed cost (uv start and imports, database create, JVM start, digest, teardown: 14 s on the JVM wheel) + 1.5 x the measured-window wall
(the factor 1.5 for the two timed cores is a guess) + warm-up and untimed data generation. The post1 estimate gave P = 28 s for its j_vtx_df process (g1, e2 and l3d shapes); this unit adds the sc shape (10 calls x 10,000 scalar rows,
2 warm-up calls, the 500-row WAL probe): about 2 s more, so P = 30 s for every arm of every regime (a WAL-on run of the released route is assumed to cost no more than that: it is a guess). G = night_arm_gate and start-temperature cool-down
per arm run (default 25 s, the least certain input: the result-transport study ran about twice its model)."""
import sys

G = float(sys.argv[1]) if len(sys.argv) > 1 else 25.0
P = 30.0
U = {"j_dur_on": 3, "j_dur_off": 3, "j_dur_asis": 2}   # unit: arms per round (A B Z, A B Z, A B)
ROUNDS, CAP_ROUNDS = 13, 15   # rounds 0..12 planned; 0..14 when a gating figure stays WEAK (one top-up step of 2)


def hours(g, rounds):
    return {u: rounds * arms * (P + g) / 3600.0 for u, arms in U.items()}


if __name__ == "__main__":
    per = hours(G, ROUNDS)
    print(f"| unit | seconds per process (P) | arms | rounds | hours (G = {G:g} s per arm run) |")
    print("|---|---|---|---|---|")
    for u, arms in U.items():
        print(f"| `{u}` | {P:g} | {arms} | {ROUNDS} | {per[u]:.2f} |")
    print("")
    for g in (15.0, G, 40.0):
        print(f"G = {g:g} s: planned {sum(hours(g, ROUNDS).values()):.2f} h, at the cap (rounds 0..{CAP_ROUNDS - 1}) {sum(hours(g, CAP_ROUNDS).values()):.2f} h, {ROUNDS * sum(U.values())} arm runs planned")
