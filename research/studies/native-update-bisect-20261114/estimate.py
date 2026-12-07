#!/usr/bin/env python3
"""REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
estimate.py [--md]: the timed-hour ESTIMATE of README section 7 by arithmetic from MEASURED durations of the post3 glue study's release gate (../post3-glue-ab-laptop-20261114/gate2/ab, the native units n_ctl, n_tx, n_upd, n_vec on the same laptop, cores 6,7, same lock and gates).
Run: uv run --no-project python -I estimate.py [--md]. Nothing here is measured for THIS study; what is measured is read from the gate2 run files:
  F  fixed seconds of one native process = the median over arm-A runs of the n_tx process seconds (t1 - t0 of the .meta) minus the time its own windows take (RESULT n_tx_empty and n_tx_insert, 22,000 operations each incl. warm-up);
  G  seconds between the end of one run and the start of the next inside gate2 (night gate and cool-down), mean of the gaps shorter than 600 s;
  ins  the laptop's cost of one begin / INSERT / commit = the median n_tx_insert of the A runs of rounds >= 1 (us).
ASSUMED (not measured, flagged): update = 0.84 x ins and delete = 2.0 x ins (the paper rows of the issue: 0.084 and 0.180 against 0.089 ms), read = 0.6 x ins, the bare UPDATE of the fifth phase = update, a scan of one row = 15 us (to_list of a 3-field row), 0.1 s for the schema and the engine settings read.
A process of n_crud runs warm-up (4 phases x 2,000 operations), four timed phases of 20,000, the untimed fill (20,000 inserts) and the fifth phase (20,000), and 3 parity scans of 20,000 rows plus the read check; n_crud1k runs the same warm-up and four phases of 1,000."""
import glob
import json
import os
import re
import statistics
import sys

H = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(H, "../post3-glue-ab-laptop-20261114/gate2/ab")
RATIO_UPD, RATIO_DEL, RATIO_READ, SCAN_US, SETUP_S = 0.84, 2.0, 0.6, 15.0, 0.1
ARMS, PLANNED, CAP = 5, 13, 21   # A B C D Z; rounds 0..12; rounds 0..20


def read_gate():
    runs = []
    for meta in glob.glob(GATE + "/n_*.meta"):
        base = os.path.basename(meta)[:-5].split(".")
        if len(base) != 3 or not base[2].isdigit():
            continue
        j = json.load(open(meta))
        t = open(meta[:-5] + ".txt", errors="replace").read()
        runs.append({"unit": base[0], "arm": base[1], "k": int(base[2]), "t0": j["t0"], "t1": j["t1"], "txt": t})
    return runs


def result(t, fig):
    m = re.search(r"^RESULT " + re.escape(fig) + r" (\S+) us", t, re.M)
    return float(m.group(1)) if m else None


def main(md):
    runs = read_gate()
    if not runs:
        sys.exit("estimate.py: no gate2 runs found in " + GATE)
    tx = [r for r in runs if r["unit"] == "n_tx" and r["arm"] == "A" and r["k"] >= 1 and result(r["txt"], "n_tx_insert") is not None]
    ins = statistics.median(result(r["txt"], "n_tx_insert") for r in tx)
    fixed = statistics.median((r["t1"] - r["t0"]) - 22_000 * (result(r["txt"], "n_tx_empty") + result(r["txt"], "n_tx_insert")) * 1e-6 for r in tx)
    s = sorted(runs, key=lambda r: r["t0"])
    gaps = [b["t0"] - a["t1"] for a, b in zip(s, s[1:]) if 0 <= b["t0"] - a["t1"] < 600]
    gate = statistics.mean(gaps)   # the mean, not the median: the median gap is a quick gate, the mean carries the cool-down waits that make some gaps long
    upd, dele, rd = ins * RATIO_UPD, ins * RATIO_DEL, ins * RATIO_READ
    per4 = ins + rd + upd + dele   # microseconds of one operation of each of the four phases

    def process_s(ops, warm, notx):
        win = (warm * per4 + ops * per4) * 1e-6
        if notx:
            win += ops * ins * 1e-6 + ops * upd * 1e-6            # untimed fill + the bare UPDATE phase
        scans = (3 * ops if notx else 2 * ops) * SCAN_US * 1e-6      # scans after insert, update and the fifth phase (the read check is in memory)
        return fixed + SETUP_S + win + scans
    units = {"n_crud": (process_s(20_000, 2_000, True), ARMS), "n_crud1k": (process_s(1_000, 2_000, False), ARMS)}

    def hours(g, rounds):
        return sum(rounds * arms * (p + g) / 3600.0 for (p, arms) in units.values())
    lines = [f"inputs read from {os.path.relpath(GATE, H)}: {len(runs)} native gate2 runs; F = {fixed:.2f} s per process; G = {gate:.1f} s between runs (mean of {len(gaps)} gaps, median {statistics.median(gaps):.1f} s); n_tx_insert A median = {ins:.1f} us per begin/INSERT/commit",
             f"modelled op cost (us): insert {ins:.1f}, read {rd:.1f}, update {upd:.1f}, delete {dele:.1f}", "",
             "| unit | seconds per process (P) | arms | rounds planned | hours at the measured G | rounds at the cap | hours at the cap |", "|---|---|---|---|---|---|---|"]
    for u, (p, arms) in units.items():
        lines.append(f"| `{u}` | {p:.1f} | {arms} | {PLANNED} | {PLANNED * arms * (p + gate) / 3600:.2f} | {CAP} | {CAP * arms * (p + gate) / 3600:.2f} |")
    lines += ["", f"planned (rounds 0..{PLANNED - 1}): {hours(gate, PLANNED):.2f} h at G = {gate:.1f} s; {hours(5.0, PLANNED):.2f} h at G = 5 s; {hours(30.0, PLANNED):.2f} h at G = 30 s",
              f"at the cap (rounds 0..{CAP - 1}): {hours(gate, CAP):.2f} h at G = {gate:.1f} s; {hours(5.0, CAP):.2f} h at G = 5 s; {hours(30.0, CAP):.2f} h at G = 30 s",
              f"runs planned {PLANNED * ARMS * len(units)}; at the cap {CAP * ARMS * len(units)}; process seconds per round of both units and all arms {ARMS * sum(p for (p, _a) in units.values()):.0f}"]
    # SECOND RUN (README amendment of 2026-11-14): unit n_crudcell only, OUT=ab2. The cost of the cell's own phases is MODELLED from n_tx_insert as above; the load rates are ASSUMED (nothing in this study measures them):
    # dry.sh runs one full-scale untimed process of the unit and prints its real seconds, which replace these.
    LI_ROWS_PER_S, PART_ROWS_PER_S, INDEX_S, GEN_S = 100_000.0, 40_000.0, 1.0, 0.5
    new_order, payment = ins + rd + upd, rd + upd + ins   # begin + SELECT + INSERT + UPDATE + commit, and the same three statements of the payment (ASSUMED)
    c_ops, c_warm, c_crud, li_rows, part_rows = 1_000, 2_000, 1_000, 300_000, 200_000   # must equal SCALE["n_crudcell"]["full"] of bisect_ab.py
    win = (c_warm * (new_order + payment + per4) + c_ops * (new_order + payment) + c_crud * per4) * 1e-6
    scans = (3 * c_crud + 2 * (c_warm + c_ops)) * SCAN_US * 1e-6
    p_cell = fixed + SETUP_S + GEN_S + li_rows / LI_ROWS_PER_S + part_rows / PART_ROWS_PER_S + INDEX_S + win + scans

    def hours_cell(g, rounds):
        return rounds * ARMS * (p_cell + g) / 3600.0
    lines += ["", "SECOND RUN (ab2, unit n_crudcell only; the first run above is finished). Modelled: new-order = payment = begin + SELECT + INSERT + UPDATE + commit costs; assumed: LineItem load 100,000 rows/s, Part load 40,000 rows/s, 1.0 s for the l_shipdate index, 0.5 s for the generator", "",
              "| unit | seconds per process (P) | arms | rounds planned | hours at the measured G | rounds at the cap | hours at the cap |", "|---|---|---|---|---|---|---|",
              f"| `n_crudcell` | {p_cell:.1f} | {ARMS} | {PLANNED} | {hours_cell(gate, PLANNED):.2f} | {CAP} | {hours_cell(gate, CAP):.2f} |", "",
              f"planned (rounds 0..{PLANNED - 1}): {hours_cell(gate, PLANNED):.2f} h at G = {gate:.1f} s; {hours_cell(5.0, PLANNED):.2f} h at G = 5 s; {hours_cell(30.0, PLANNED):.2f} h at G = 30 s",
              f"at the cap (rounds 0..{CAP - 1}): {hours_cell(gate, CAP):.2f} h at G = {gate:.1f} s; {hours_cell(5.0, CAP):.2f} h at G = 5 s; {hours_cell(30.0, CAP):.2f} h at G = 30 s",
              f"runs planned {PLANNED * ARMS}; at the cap {CAP * ARMS}; process seconds per round {ARMS * p_cell:.0f}"]
    print("\n".join(lines))


if __name__ == "__main__":
    main("--md" in sys.argv)
