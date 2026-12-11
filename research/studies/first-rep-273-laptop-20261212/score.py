"""Score the first-repetition study (README.md, the rules were fixed before any run): python -I score.py OUTDIR.

For each arm, condition (U, W, E) and block, the ratio of repetition 1 to the median of repetitions 2 and 3, per metric, as T9 and
experiments/first_rep_check.py compute it (a ratio above 2 marks the cell). Then, per arm, the reading of the three causes by the rules below.
The same code reads every engine. Prints tables only; numbers in posts come from this output."""
import glob
import json
import os
import statistics as st
import sys

THRESHOLD = 2.0          # T9
LEVEL = 1.5              # E against W: all repetitions this much slower than the warm ones is a cold-cache effect
METRICS = ("retrieval_p50_ms", "warm_retrieval_p50_ms", "filtered_p50_ms", "warm_filtered_p50_ms", "hybrid_p50_ms")


def load(d):
    reps = {}
    for p in sorted(glob.glob(os.path.join(d, "rep_*_*_*_*.json"))):
        r = json.load(open(p))
        if r["rep"] >= 1 and r.get("exit") == 0 and r.get("metrics"):
            reps.setdefault((r["arm"], r["cond"], r["block"]), {})[r["rep"]] = r
    return reps


def ratio(rs, m):
    v = {k: (r["metrics"] or {}).get(m) for k, r in rs.items()}
    if all(isinstance(v.get(k), (int, float)) for k in (1, 2, 3)) and min(v[2], v[3]) > 0:
        return v[1] / st.median([v[2], v[3]])
    return None


def level(rs, m):
    xs = [(r["metrics"] or {}).get(m) for r in rs.values()]
    xs = [x for x in xs if isinstance(x, (int, float))]
    return st.median(xs) if xs else None


NO_EVICT = {"arcadedb_e2_server"}   # the served arm runs U and W only


def read_arm(arm, by_cond, lvm, prime_failed=()):
    """The reading of one arm. by_cond[c] is a list of per-block lists of ratios (None = a ratio that could not be computed).
    Every condition the arm runs must have at least one block and no missing ratio, else the reading is "incomplete": a missing
    ratio is not evidence that the effect did not reproduce."""
    need = ["U", "W"] + ([] if arm in NO_EVICT else ["E"])
    bad = [c for c in need if c in prime_failed or not by_cond.get(c) or any(x is None for row in by_cond[c] for x in row)]
    if bad:
        return "incomplete: no reading, ratios missing or not run for condition(s) " + ", ".join(bad)
    # the README's rule: per metric the median over blocks, then the largest metric (one slow block must not decide)
    top = lambda c: max(st.median(col) for col in zip(*by_cond[c]))  # noqa: E731
    u, w = top("U"), top("W")
    if u <= THRESHOLD:
        return "first repetition NOT slower in this study (U ratio at or below 2): the effect did not reproduce here"
    if w > THRESHOLD:
        return "slower even after a prime run: not host-level state; in-process or per-run engine state (engine configuration) is the next arm"
    if lvm is None and arm not in NO_EVICT:
        return "incomplete: no reading, the E level over W level could not be computed"
    if lvm is not None and lvm > LEVEL:
        return "cold cache: evicting the engine's files makes every repetition slower, and a warm host removes the first-repetition effect"
    return "first-run state of the host that eviction of the engine's files does not recreate (code or image first use), removed by a prime run"


def main(d):
    reps = load(d)
    arms = sorted({k[0] for k in reps})
    print(f"repetitions read: {sum(len(v) for v in reps.values())} in {len(reps)} runs of 3\n")
    verdicts = {}
    for arm in arms:
        print(f"### {arm}\n\n| condition | block | " + " | ".join(m.replace("_p50_ms", "") for m in METRICS) + " | resident before rep 1 | after evict |\n|---|---|" + "---|" * (len(METRICS) + 2))
        by_cond = {"U": [], "W": [], "E": []}
        for (a, c, b), rs in sorted(reps.items()):
            if a != arm:
                continue
            rr = [ratio(rs, m) for m in METRICS]
            by_cond[c].append(rr)
            r1 = rs.get(1, {})
            fr = lambda x: "n/a" if not x or x.get("fraction") is None else f"{x['fraction']:.2f}"  # noqa: E731
            print(f"| {c} | {b} | " + " | ".join("n/a" if x is None else f"{x:.2f}" for x in rr) + f" | {fr(r1.get('resident_before'))} | {fr(r1.get('resident_after_evict'))} |")
        med = {c: [st.median([x for x in col if x is not None]) if any(x is not None for x in col) else None for col in zip(*rows)] if rows else None for c, rows in by_cond.items()}
        top = lambda c: None if not med[c] else max([x for x in med[c] if x is not None], default=None)  # noqa: E731
        print("\nmedian ratio over blocks, largest metric: " + ", ".join(f"{c} {top(c):.2f}" if top(c) is not None else f"{c} none" for c in "UWE"))
        # level of E against W: repetitions of E over repetitions of W, same block, the metric with the largest U ratio
        lv = []
        for (a, c, b), rs in reps.items():
            if a == arm and c == "E" and (arm, "W", b) in reps:
                for m in METRICS:
                    x, y = level(rs, m), level(reps[(arm, "W", b)], m)
                    if x and y:
                        lv.append(x / y)
        lvm = st.median(lv) if lv else None
        v = read_arm(arm, by_cond, lvm, {os.path.basename(p).split('_')[-1] for p in glob.glob(os.path.join(d, f'prime_failed_{arm}_[0-9]*_?'))})
        verdicts[arm] = v
        print(f"E level over W level, median over metrics and blocks: {'n/a' if lvm is None else f'{lvm:.2f}'}\nreading: {v}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
