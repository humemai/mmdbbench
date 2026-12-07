#!/usr/bin/env python3
"""odds_l5l6.py PICKS_JSON: how likely the registered stability rule of the pilot (#164) leaves each real cell of legs L5 and L6 UNDECIDED, from the landed
solo wall times of that cell. Standard library only. Model (an assumption): wall times of one cell are normal in the logarithm, with the sigma estimated from
the landed range (range / expected range of n normals); the start and the end set are 3 independent runs each. A target is stable when both sets spread at most
3 percent (largest to smallest) and their medians differ by at most 3 percent. It ignores drift, so the true odds of a stable target are no better than these."""
import json
import math
import random
import sys

D2 = {2: 1.128, 3: 1.693, 4: 2.059, 5: 2.326, 6: 2.534}
LIMIT, SEED, DRAWS = 0.03, 20261127, 200000


def main():
    picks = json.load(open(sys.argv[1], encoding="utf-8"))["picks"]
    rng = random.Random(SEED)
    for leg, klass in (("L5", "disk I/O"), ("L6", "cache and latency")):
        both = 1.0
        for c in picks[klass]:
            spread = (c["wall_max_s"] - c["wall_min_s"]) / c["wall_s"]
            sigma = spread / D2[c["n_wall"]]
            good = 0
            for _ in range(DRAWS):
                a = sorted(math.exp(rng.gauss(0, sigma)) for _ in range(3))
                b = sorted(math.exp(rng.gauss(0, sigma)) for _ in range(3))
                good += a[2] / a[0] - 1 <= LIMIT and b[2] / b[0] - 1 <= LIMIT and abs(b[1] / a[1] - 1) <= LIMIT
            p = good / DRAWS
            both *= p
            print(f"{leg} {c['cell']} {c['arm']}: landed solo wall {c['wall_min_s']:.1f} to {c['wall_max_s']:.1f} s over {c['n_wall']} runs, spread {spread:.4f}, sigma {sigma:.4f}; "
                  f"odds of a stable reference {p:.3f}")
        print(f"{leg}: odds that both targets have a stable reference {both:.3f}")


if __name__ == "__main__":
    main()
