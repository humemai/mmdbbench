#!/usr/bin/env python3
"""odds.py [OUT]: how often the cell rule of analyze.py says PASS or FAIL, simulated with analyze.verdict itself (normal noise on the log index, 3 solo
and 5 parallel runs, the bound taken from the simulated solo runs as analyze.bounds takes it, without the family floor). Chooses nothing at run time:
analyze.K is fixed, and this file shows that it is the smallest step of 0.1 at which a cell with no shift passes in at least 80 % of draws.
    uv run --no-project --with numpy --with scipy python odds.py odds.out.txt"""
import math
import random
import statistics
import sys

import analyze

DRAWS, SEED = 4000, 20261202


def rate(s, shift_in_bounds, k, par_noise=1.0, outlier=0.0):
    rng = random.Random(SEED)
    got = {"PASS": 0, "FAIL": 0, "UNDECIDED": 0, "NOT-DECIDABLE": 0}
    for _ in range(DRAWS):
        solo = [rng.gauss(0, s) for _ in range(3)]
        b = max(analyze.BOUND_MIN, math.exp(k * statistics.stdev(solo)) - 1)
        shift = shift_in_bounds * math.log1p(b)
        par = [rng.gauss(shift, s * par_noise) + (math.log(1.1) if rng.random() < outlier else 0) for _ in range(5)]
        got[analyze.verdict(par, solo, b, 0, {})[0]] += 1
    return {k_: 100.0 * v / DRAWS for k_, v in got.items()}


def main(argv):
    lines = [f"seed {SEED}, {DRAWS} draws per line, rule of analyze.py, K = {analyze.K}", "",
             "K rule at a solo deviation of 2 % (the 3 % floor rarely binds): PASS with no shift, percent"]
    chosen = None
    for step in range(20, 46):
        k = step / 10
        p = rate(0.02, 0.0, k)
        passed = p["PASS"] / max(1e-9, 100 - p["NOT-DECIDABLE"]) * 100
        lines.append(f"  K {k:.1f}: PASS {passed:5.1f} of the decidable draws ({p['NOT-DECIDABLE']:.1f} not decidable)")
        if passed >= 80 and chosen is None:
            chosen = k
            break
    lines += [f"  smallest K with at least 80 %: {chosen}", "",
              f"{'case':44} {'PASS':>6} {'FAIL':>6} {'UNDEC':>6} {'NOT-D':>6}   (percent)"]
    for s in (0.005, 0.01, 0.02, 0.03):
        lines.append(f"solo deviation {s:.1%}")
        for name, kw in (("no shift", {"shift_in_bounds": 0}), ("shift of half the bound", {"shift_in_bounds": 0.5}),
                         ("shift at the bound", {"shift_in_bounds": 1}), ("shift of twice the bound", {"shift_in_bounds": 2}),
                         ("no shift, parallel runs twice as noisy", {"shift_in_bounds": 0, "par_noise": 2}),
                         ("no shift, 5 % of parallel runs 10 % slow", {"shift_in_bounds": 0, "outlier": 0.05})):
            p = rate(s, k=analyze.K, **kw)
            lines.append(f"  {name:42} {p['PASS']:6.1f} {p['FAIL']:6.1f} {p['UNDECIDED']:6.1f} {p['NOT-DECIDABLE']:6.1f}")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    if argv:
        with open(argv[0], "w", encoding="utf-8") as fh:
            fh.write(text)
    return 0 if chosen == analyze.K else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
