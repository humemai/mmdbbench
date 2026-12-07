#!/usr/bin/env python3
"""REMOVE WHEN: the post3-glue-ab-laptop study (README.md here) is finished.
estimate.py [G]: the timed-hour ESTIMATE of README section 7, by arithmetic from the table below (nothing measured here). Run: uv run --no-project python -I estimate.py
P = seconds of one process = fixed cost (uv start, imports, database create, isolate or JVM start, teardown) + the untimed setup, generation and parity checks + the warm-up and measured windows, each from an ASSUMED per-operation cost
(JVM query 0.25 ms, to_list 0.5 us per row plus 40 us per call, iter_dicts 50 us per row, native transaction 40 us empty and 150 us with an INSERT, record save 150 us, a 128-float row insert 15 us, 100,000 rows of an Arrow or list load 0.5 s).
CALIBRATION (the reason the numbers here are far below the post1 study's own estimate): the post1 glue study (bindings-post1-glue-ab-laptop-20261109, OUT ab2, 402 runs, rounds 0..14) was ESTIMATED at 4.93 h planned, with 12 to 14 s of fixed cost
per process and G = 25 s per arm run; it MEASURED 0.93 h of process time (median 2.4 s for a whole native n_rowops process, 4.1 s for a whole JVM j_li_num process) and 1.55 h of wall span, about 5.6 s per run for the gates, cool-downs and scoring.
So here the fixed cost is 2.5 s native and 3.5 s JVM, and G defaults to 10 s (twice the post1 measurement; the sensitivity lines show 5 s and 30 s). The per-operation costs are guesses: the figure that can be most wrong is the iter_dicts pass over 100,000 rows
(one crossing per row; 2 measured calls plus one warm-up pass of 10,000 rows), which is about half of the JVM read time. The dry run (dry.sh) prints the real per-process seconds; replace the P column with them before queueing."""
import sys

G = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
# unit: (PR it decides, P seconds per process, arms)
U = {
    "j_rd_plain": ("#382", 24, 3), "j_rd_tagged": ("#382 (guard)", 30, 3), "j_ins_ts": ("#383", 20, 3), "j_ctl": ("control", 7.5, 3),
    "n_tx": ("native-tx", 7, 3), "n_upd": ("native-update", 9, 3), "n_vec": ("native-vec", 7, 3), "n_ctl": ("control", 5, 3),
}
PLANNED = 13   # rounds 0..12
CAP = 21       # rounds 0..20


def hours(g, rounds):
    return sum(rounds * arms * (p + g) / 3600.0 for (_pr, p, arms) in U.values())


def hours_unit(u, g, rounds):
    _pr, p, arms = U[u]
    return rounds * arms * (p + g) / 3600.0


if __name__ == "__main__":
    print(f"| unit | PR | seconds per process (P) | arms | rounds | hours at G = {G:g} s |")
    print("|---|---|---|---|---|---|")
    for u, (pr, p, arms) in U.items():
        print(f"| `{u}` | {pr} | {p:g} | {arms} | {PLANNED} | {hours_unit(u, G, PLANNED):.2f} |")
    print("")
    for g in (5.0, G, 30.0):
        print(f"G = {g:g} s: planned (rounds 0..{PLANNED - 1}) {hours(g, PLANNED):.2f} h, at the cap (rounds 0..{CAP - 1}) {hours(g, CAP):.2f} h")
    runs = PLANNED * 3 * len(U)
    print(f"runs planned: {runs}; at the cap {CAP * 3 * len(U)}; process seconds per round of all units and arms: {3 * sum(p for (_pr, p, _a) in U.values()):.0f}")
