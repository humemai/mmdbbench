#!/usr/bin/env python3
"""estimate.py: the hours model of the study, printed (never typed into the README by hand). Parameters are ASSUMPTIONS taken from the earlier studies' round costs; the dry run (logs/<unit>/dry.log
timestamps) replaces them. Sources: driver-hotpath-laptop-20261023 ab3 (median run 4.4 s for 3 ops x 2500 calls, 6.8 s median gap between rounds, 21 files), protocol-audit3 (one-row call 0.12 to 0.5 ms,
100-row read about 1 ms, 10k-row load about 0.3 s), exact-vs-graph run_ab.sh (night_arm_gate cools to within 2 C, cap NIGHT_COOL_CAP_S)."""
RUN_S = {"L": 30, "X": 45, "O": 55, "Z": 45, "G": 45, "P": 12, "B": 10, "M": 12, "D": 4}   # client seconds per run at CALLS=2000 (L is the lightest path; X, O, Z slower per call)
GATE_S = 25          # night_gate + night_arm_gate per run: quiet gate 30 s sampling is overlapped by the previous arm's end; arm gate cools a 40 s run to within 2 C (cap 90 s); average assumed 25 s
ROUND_FIXED_S = 15   # container cpuset moves, lock hand-over, sleep 5
ROUNDS, CAP = 13, 21  # rounds 0..12; cap 20 means 21 unit-rounds
UNITS = {"jvm": list("LXOGZPBMD"), "native": list("LXOGZPBMD")}   # the native unit drops arms whose port is down (README Protocols); the model keeps them all (upper bound)
SETUP_H = 0.10       # per unit: container start, data load (setup_data.py), uv env checks


def unit_round_s(arms):
    return sum(RUN_S[a] + GATE_S for a in arms) + ROUND_FIXED_S


tot_typ = tot_cap = 0.0
for u, arms in UNITS.items():
    r = unit_round_s(arms)
    typ, cap = ROUNDS * r / 3600 + SETUP_H, CAP * r / 3600 + SETUP_H
    tot_typ += typ
    tot_cap += cap
    print("unit %-6s arms %d: unit-round %.1f min; typical %d rounds %.2f h; cap %d rounds %.2f h" % (u, len(arms), r / 60, ROUNDS, typ, CAP, cap))
head = list("LXOGZ")
print("headline arms only (no compatibility reference group): unit-round %.1f min" % (unit_round_s(head) / 60))
print("TOTAL timed lane, both units: typical %.1f h, cap %.1f h (range: x0.7 .. x1.5 of typical for run seconds and gate waits)" % (tot_typ, tot_cap))
print("light gate (release.sh: both units, correctness + dry run, cores 14,15): about 1.0 h (model: 2 x (server 2 min + correctness 15 min + dry round 12 min))")
print("prep (fetch.sh): 10 min online, untimed")
print("headline arms only, both units: typical %.1f h, cap %.1f h" % (2 * (ROUNDS * unit_round_s(head) / 3600 + SETUP_H), 2 * (CAP * unit_round_s(head) / 3600 + SETUP_H)))
