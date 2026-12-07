#!/usr/bin/env python3
"""estimate_mini.py [--p-seconds S] (2026-11-14; REMOVE WHEN: the native-update-bisect study is finished). The timed-hour ESTIMATE of the mini run (unit n_crudcell, 5 arms, rounds 0..12 planned, 0..20 at the cap).
No argument: runs ../estimate.py (arithmetic on the laptop's measured post3 gate2 files; the laptop only) and reads its n_crudcell row (seconds per process P, on the laptop) from the output.
The mini's rates are UNKNOWN. ASSUMED, flagged in the output: the mini runs the glue figures 1.5 times slower than the laptop's E cores (the lane kit's assumption, research/mini-ab-lanes-20261114/README.md section 8;
the pilot there was meant to measure it) and the seconds between runs G (night gate, 70 C wait, cool-down) are 10, 60 or 180 s (10 s is the lane kit's assumption; 181 s is the one wait seen in ~/STATUS.txt on 2026-11-14 at qOC31).
With --p-seconds S (the real seconds of one full-scale n_crudcell process on the mini, printed by mini_dry.sh) P is taken from the mini and only G stays an assumption. Needs no data: runs on the mini too in that form."""
import argparse
import os
import re
import subprocess
import sys

H = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(H)
ARMS, PLANNED, CAP = 5, 13, 21
SLOWDOWN = 1.5
G_SCENARIOS = (10.0, 60.0, 180.0)


def laptop_p():
    out = subprocess.run([sys.executable, "-I", os.path.join(STUDY, "estimate.py")], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit("estimate_mini.py: estimate.py failed (it reads the laptop's gate2 files):\n" + out.stderr[-400:])
    m = re.search(r"\| `n_crudcell` \| ([0-9.]+) \| ", out.stdout)
    g = re.search(r"G = ([0-9.]+) s between runs", out.stdout)
    if not m or not g:
        sys.exit("estimate_mini.py: could not read the n_crudcell row or G from estimate.py's output")
    return float(m.group(1)), float(g.group(1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--p-seconds", type=float)
    a = ap.parse_args()
    lines = []
    if a.p_seconds is not None:
        p, src = a.p_seconds, f"P = {a.p_seconds:.1f} s per process: MEASURED on the mini by mini_dry.sh (one full-scale untimed process of arm A, incl. uv start)"
    else:
        lp, lg = laptop_p()
        p = lp * SLOWDOWN
        src = f"P = {lp:.1f} s (laptop model of estimate.py) x {SLOWDOWN} = {p:.1f} s: the laptop's G was {lg:.1f} s; the factor {SLOWDOWN} is ASSUMED (the lane kit's guess), nothing here is measured on the mini"
    lines.append("MINI ESTIMATE, unit n_crudcell, 5 arms (A B C D Z), one process per arm and round, solo")
    lines.append(src)
    lines.append("G = seconds between two runs (night gate, 70 C start wait, cool-down), UNKNOWN for the mini, three assumed values")
    lines.append("")
    lines.append("| G (s, assumed) | hours planned (rounds 0..12, 65 runs) | hours at the cap (rounds 0..20, 105 runs) |")
    lines.append("|---|---|---|")
    for g in G_SCENARIOS:
        lines.append(f"| {g:.0f} | {PLANNED * ARMS * (p + g) / 3600:.2f} | {CAP * ARMS * (p + g) / 3600:.2f} |")
    lines.append("")
    lines.append("Not in these hours: the score runs between rounds (seconds each, after round 12 and after every top-up pair), the one-time prep (unzip of four wheels), the dry run (mini_dry.sh, about 10 minutes).")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
