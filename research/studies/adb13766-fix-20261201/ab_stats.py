#!/usr/bin/env python3
"""ab_stats.py DIR [--min-ms 1] [--all] [--cols]: statistics for an interleaved A/B timing run.

DIR holds the run outputs written by ab_run.sh: <arm>.<k>.txt, arm = old | new, k = 0..N (run 0 of each arm is the warm-up and is discarded).
Every time or rate figure (same extraction as timing_screen.py: a number followed by a time or rate unit) is keyed by its line text with the
numbers removed plus its position in the line; the key's values over the kept runs form one sample per arm. Per key:
ratio = median(new) / median(old) for a time, median(old) / median(new) for a rate (>1 = new slower), the two-sided Mann-Whitney U p-value
(exact permutation test when both samples have at most 10 values, else the normal approximation with tie correction), and a bootstrap 95%
interval of the ratio of medians (10,000 resamples, seed 1). Prints keys sorted by |log ratio|; with --all every key, otherwise the keys whose
median is at least --min-ms ms (times) and whose interval excludes 1.
--cols reads unit-less table rows instead (a label followed by one or two decimals, taken as milliseconds), for CypherPointLookupParams.
"""
import glob, itertools, math, os, random, re, statistics, sys

NUM = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s?(ms|µs|μs|us|ns|sec|secs|seconds|s|min|M/s|K/s|ops/s|rows/s|docs/s|qps|MB/s)\b")
TO_MS = {"ms": 1, "µs": 1e-3, "μs": 1e-3, "us": 1e-3, "ns": 1e-6, "s": 1000, "sec": 1000, "secs": 1000, "seconds": 1000, "min": 60000}


ANYNUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
COLS = re.compile(r"^(\s*\S.*?[A-Za-z$:)])\s+(\d+\.\d+)(?:\s+(\d+\.\d+))?\s*$")


def figures(path):
    out = {}
    seen = {}
    cols = "--cols" in sys.argv
    for l in open(path, errors="replace").read().splitlines():
        if l.startswith("#"):
            continue
        if cols:
            # unit-less table rows ('label  p50  p99', both in ms): the trailing decimals are the figures
            m = COLS.match(l)
            if m:
                for i, g in enumerate((m.group(2), m.group(3))):
                    if g:
                        out[(m.group(1).strip(), i, "ms")] = float(g)
            continue
        key = ANYNUM.sub("<N>", l).strip()
        occ = seen.get(key, 0)  # the same line text can occur more than once in one run (disk then tmpfs); the n-th occurrence pairs with the n-th
        seen[key] = occ + 1
        for i, m in enumerate(NUM.finditer(l)):
            v = float(m.group(1).replace(",", ""))
            u = m.group(2)
            out[(key + f" #{occ}", i, u)] = v * TO_MS.get(u, 1) if u in TO_MS else v
    return out


def mwu_p(x, y):
    n1, n2 = len(x), len(y)
    allv = sorted(x + y)
    ranks = {}
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1] == allv[i]:
            j += 1
        ranks[allv[i]] = (i + j) / 2 + 1
        i = j + 1
    r1 = sum(ranks[v] for v in x)
    u1 = r1 - n1 * (n1 + 1) / 2
    u = min(u1, n1 * n2 - u1)
    if n1 <= 10 and n2 <= 10:
        # exact: all splits of the pooled ranks
        pool = [ranks[v] for v in x + y]
        tot = cnt = 0
        for comb in itertools.combinations(range(n1 + n2), n1):
            s = sum(pool[k] for k in comb)
            uu = s - n1 * (n1 + 1) / 2
            tot += 1
            if min(uu, n1 * n2 - uu) <= u + 1e-9:
                cnt += 1
        return cnt / tot
    ties = {}
    for v in allv:
        ties[v] = ties.get(v, 0) + 1
    n = n1 + n2
    sigma2 = n1 * n2 / 12 * ((n + 1) - sum(t ** 3 - t for t in ties.values()) / (n * (n - 1)))
    if sigma2 <= 0:
        return 1.0
    z = (abs(u1 - n1 * n2 / 2) - 0.5) / math.sqrt(sigma2)
    return math.erfc(z / math.sqrt(2))


def boot_ci(old, new, rate, reps=10000):
    rnd = random.Random(1)
    rs = []
    for _ in range(reps):
        o = statistics.median(rnd.choices(old, k=len(old)))
        n = statistics.median(rnd.choices(new, k=len(new)))
        if o <= 0 or n <= 0:
            continue
        rs.append(o / n if rate else n / o)
    rs.sort()
    return rs[int(0.025 * len(rs))], rs[int(0.975 * len(rs)) - 1]


def main():
    d = sys.argv[1]
    min_ms = float(sys.argv[sys.argv.index("--min-ms") + 1]) if "--min-ms" in sys.argv else 1.0
    show_all = "--all" in sys.argv
    runs = {"old": {}, "new": {}}
    for arm in runs:
        for f in sorted(glob.glob(os.path.join(d, f"{arm}.*.txt"))):
            k = int(os.path.basename(f).split(".")[1])
            if k == 0:
                continue
            runs[arm][k] = figures(f)
    n_old, n_new = len(runs["old"]), len(runs["new"])
    print(f"{d}: kept runs old={n_old} new={n_new} (run 0 of each arm discarded)")
    keys = set()
    for arm in runs:
        for fg in runs[arm].values():
            keys |= set(fg)
    rows = []
    for key in keys:
        old = [fg[key] for fg in runs["old"].values() if key in fg]
        new = [fg[key] for fg in runs["new"].values() if key in fg]
        if len(old) < 3 or len(new) < 3:
            continue
        rate = key[2] not in TO_MS
        mo, mn = statistics.median(old), statistics.median(new)
        if mo <= 0 or mn <= 0:
            continue
        ratio = mo / mn if rate else mn / mo
        p = mwu_p(old, new)
        lo, hi = boot_ci(old, new, rate)
        big = rate or max(mo, mn) >= min_ms
        rows.append((abs(math.log(ratio)), key, len(old), len(new), mo, mn, ratio, p, lo, hi, big))
    for _, key, no, nn, mo, mn, ratio, p, lo, hi, big in sorted(rows, reverse=True):
        excl = lo > 1 or hi < 1
        if not (show_all or (big and excl)):
            continue
        print(f"ratio {ratio:5.2f} CI [{lo:4.2f}, {hi:4.2f}] p={p:.4f} n={no}/{nn} median old {mo:g} new {mn:g} {"ms" if key[2] in TO_MS else key[2]} | figure {key[1]} of {key[0][:90]}")
    print(f"keys {len(rows)}; shown {'all' if show_all else 'those with interval excluding 1 and median >= %g ms' % min_ms}")


main()
