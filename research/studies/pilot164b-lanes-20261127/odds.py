#!/usr/bin/env python3
"""odds.py: how often each verdict of judge.py comes out under stated assumptions, and the rule that chooses the bound and the round count. Standard library only.
The verdicts are judge.arm_verdict and judge.combine themselves.

MODEL (assumptions, none of them measured for this pilot). ln wall of a run = arm shift + stage shift + noise + outlier:
  arm shift    0 for solo; d_idle, d_compute for the two compare arms (ln of the true ratio arm / solo);
  stage shift  N(0, s_stage), one draw per solo stage and one per compare stage of a round, shared by every run of that stage (time-of-day drift);
  noise        N(0, sigma) for solo, N(0, k * sigma) for a compare arm;
  outlier      with probability q a run takes 10 percent longer;
  invalid      each run is invalid with probability p (throttle, gate, coverage). Up to two top-up rounds run for a target with fewer than 6 valid
               pairs in an arm; a pair needs its solo run and its arm run valid.
A linear drift across the whole pilot cancels inside a round except for the order within it, which alternates; it is covered by s_stage.

SIGMA_REF = 0.0199: the 75th percentile of the solo sigma estimate over the 98 small-size cells that fit a compare lane and take 60 s or more, landed
26.11.1 rows (bench/kits-20261127/spread195.out.txt). The picks' own spreads (0 to 0.5 percent, 2 or 3 runs of one night) understate it.

BOUND RULE: the smallest bound of {3, 4, 5, 6, 8, 10} percent, and then the smallest even round count of {4, 6}, for which at sigma = SIGMA_REF and no
other effect (s_stage 0, k 1, p 0) (a) a class of two targets with no shift is PASS in at least 80 percent of draws and (b) one target whose two arms are
shifted by twice the bound is FAIL in at least 80 percent of draws.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "study"))
sys.dont_write_bytecode = True
import judge  # noqa: E402

SIGMA_REF, SEED = 0.0199, 20261127
GRID_B, GRID_N = (0.03, 0.04, 0.05, 0.06, 0.08, 0.10), (4, 6)


def one_class(rng, ntargets, n, bound, d_idle, d_comp, sigma, k=1.0, s_stage=0.0, q=0.0, p=0.0):
    """Verdicts of ntargets targets measured in the same stages."""
    min_pairs = judge.MIN_PAIRS if n == 6 else n - 1
    stages = [(rng.gauss(0, s_stage), rng.gauss(0, s_stage)) for _ in range(n + judge.TOPUPS)]

    def run(shift, sd, stage):
        if p and rng.random() < p:
            return None
        return shift + stage + rng.gauss(0, sd) + (math.log(1.10) if q and rng.random() < q else 0.0)

    out = []
    for _ in range(ntargets):
        pairs = {"idle": [], "compute": []}
        for r in range(n + judge.TOPUPS):
            if r >= n and all(len(v) >= n for v in pairs.values()):
                break
            solo = run(0.0, sigma, stages[r][0])
            for arm, shift in (("idle", d_idle), ("compute", d_comp)):
                w = run(shift, k * sigma, stages[r][1])
                if solo is not None and w is not None:
                    pairs[arm].append(w - solo)
        out.append(judge.combine([judge.arm_verdict(pairs[a], bound, min_pairs) for a in ("idle", "compute")]))
    return out


def odds(ntargets, draws, n=judge.ROUNDS, bound=judge.BOUND, **kw):
    rng = random.Random(SEED)
    c = {"PASS": 0, "FAIL": 0, "UNDECIDED": 0}
    for _ in range(draws):
        c[judge.combine(one_class(rng, ntargets, n, bound, **kw))] += 1
    return tuple(c[x] / draws for x in ("PASS", "FAIL", "UNDECIDED"))


def fmt(t):
    return f"{t[0] * 100:5.1f} {t[1] * 100:5.1f} {t[2] * 100:5.1f}"


def rule(draws):
    print(f"BOUND RULE at sigma {SIGMA_REF:.4f}: PASS of a class of two with no shift, FAIL of one target shifted by twice the bound (percent)")
    chosen = None
    for b in GRID_B:
        for n in GRID_N:
            a = odds(2, draws, n=n, bound=b, d_idle=0, d_comp=0, sigma=SIGMA_REF)[0]
            d = math.log(1 + 2 * b)
            f = odds(1, draws, n=n, bound=b, d_idle=d, d_comp=d, sigma=SIGMA_REF)[1]
            ok = a >= 0.80 and f >= 0.80
            if ok and chosen is None:
                chosen = (b, n)
            print(f"  bound {b * 100:4.0f}%  rounds {n}:  PASS {a * 100:5.1f}  FAIL {f * 100:5.1f}  {'meets both' if ok else ''}")
    print(f"CHOSEN: bound {chosen[0] * 100:.0f} percent, {chosen[1]} rounds")
    if chosen != (judge.BOUND, judge.ROUNDS):
        raise SystemExit(f"MISMATCH: judge.py has bound {judge.BOUND}, rounds {judge.ROUNDS}")


def main():
    draws = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    print(f"seed {SEED}, {draws} draws per line; judge.py: bound {judge.BOUND}, rounds {judge.ROUNDS}, at least {judge.MIN_PAIRS} pairs\n")
    rule(draws)
    lim = math.log(1 + judge.BOUND)
    truths = [("A no shift", 0.0, 0.0), ("B both arms at half the bound", lim / 2, lim / 2), ("C compute arm only at half the bound", 0.0, lim / 2),
              ("D both arms at the bound", lim, lim), ("E compute arm only at twice the bound", 0.0, 2 * lim), ("F both arms at twice the bound", 2 * lim, 2 * lim),
              ("G compare lane faster by twice the bound", -2 * lim, -2 * lim), ("H idle arm at 8.2 percent (phase P, one cell)", math.log(1.082), math.log(1.082))]
    worlds = [("sigma 0.5%", dict(sigma=0.005)), ("sigma 1.0%", dict(sigma=0.010)), ("sigma 1.99% (reference)", dict(sigma=SIGMA_REF)),
              ("sigma 3.0%", dict(sigma=0.030)), ("sigma 5.55% (p90, noisy cell)", dict(sigma=0.0555)),
              ("1.0%, compare noise x2", dict(sigma=0.010, k=2.0)), ("1.0%, stage shift 1%", dict(sigma=0.010, s_stage=0.010)),
              ("1.0%, outliers 5% of runs", dict(sigma=0.010, q=0.05)), ("1.0%, 10% runs invalid", dict(sigma=0.010, p=0.10)),
              ("pessimistic: 1.99%, x2, stage 1%, outlier 5%, invalid 10%", dict(sigma=SIGMA_REF, k=2.0, s_stage=0.01, q=0.05, p=0.10))]
    for nt, name in ((1, "ONE TARGET (also the cache and latency class, which has one cell)"), (2, "A CLASS OF TWO TARGETS (compute; disk I/O)")):
        print(f"\n{name}: PASS FAIL UNDECIDED in percent")
        for wname, w in worlds:
            print(f"  {wname}")
            for tname, di, dc in truths:
                print(f"    {tname:46s} {fmt(odds(nt, draws, d_idle=di, d_comp=dc, **w))}")
    print("\nTHE WHOLE PILOT (compute 2 targets, disk I/O 2, cache and latency 1, drawn independently): percent")
    print(f"  {'world':58s} {'truth':32s} {'all three classes have PASS or FAIL':>36s} {'at least one has':>17s} {'all three PASS':>15s}")
    for wname, w in worlds:
        for tname, di, dc in (truths[0], truths[5]):
            c2 = odds(2, draws, d_idle=di, d_comp=dc, **w)
            c1 = odds(1, draws, d_idle=di, d_comp=dc, **w)
            v2, v1 = c2[0] + c2[1], c1[0] + c1[1]
            print(f"  {wname:58s} {tname:32s} {v2 * v2 * v1 * 100:36.1f} {(1 - (1 - v2) ** 2 * (1 - v1)) * 100:17.1f} {c2[0] ** 2 * c1[0] * 100:15.1f}")
    print("\nTHE BOUND OF THE FIRST REGISTRATION (3 percent) with this design, class of two, no shift: PASS FAIL UNDECIDED")
    for s in (0.005, 0.010, SIGMA_REF):
        print(f"  sigma {s * 100:.2f}%: {fmt(odds(2, draws, bound=0.03, d_idle=0, d_comp=0, sigma=s))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
