# table.py [RESULTS_DIR]: the rebuild-scaling table for upstream posts, generated from results/n<N>-<QUANT>-p<PAR>-r<REP>.log (never typed by hand).
# Per (N, quant, threads): reps, whether every rebuild was FULL, rebuild seconds (min-max of rebuild_s_log), the engine's 'PQ computed in X ms (N vectors encoded)'
# (codebook training on at most pqTrainingLimit vectors plus encoding every vector; min-max), recall before/after.
import collections
import pathlib
import re
import sys

d = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).with_name("results"))
rx = re.compile(r"RESULT rebuild (\S+) \(re-indexes (\d+) of (\d+) live vectors\); rebuild_s_log=([0-9.]+) pq_ms=(\S+) recall ([0-9.]+) -> ([0-9.]+)")
rows = collections.defaultdict(list)
for f in sorted(d.glob("n*-*-p*-r*.log")):
    m = re.match(r"n(\d+)-([A-Z]+)-p(\d+)-r(\d+)\.log", f.name)
    hit = rx.search(f.read_text(errors="replace"))
    if m and hit:
        rows[(int(m[1]), m[2], int(m[3]))].append(hit.groups())


def rng(vals, fmt):
    lo, hi = min(vals), max(vals)
    return fmt.format(lo) if lo == hi else (fmt + " to " + fmt).format(lo, hi)


print("| vectors | encoding | build threads | runs | rebuild kind | full rebuild, s | PQ train + encode all, s | recall@10 before / after |")
print("|---|---|---|---|---|---|---|---|")
for (n, q, p), rs in sorted(rows.items()):
    kinds = {r[0] for r in rs}
    full = all(r[0] == "FULL" and r[1] == r[2] for r in rs)
    reb = rng([float(r[3]) for r in rs], "{:.1f}")
    pq = "n/a" if rs[0][4] == "null" else rng([int(r[4]) / 1000 for r in rs], "{:.1f}")
    rec = rng([float(r[5]) for r in rs], "{:.3f}") + " / " + rng([float(r[6]) for r in rs], "{:.3f}")
    print(f"| {n:,} | {'PQ16' if q == 'PRODUCT' else q} | {p} | {len(rs)} | {'FULL, all rows re-indexed' if full else '/'.join(sorted(kinds))} | {reb} | {pq} | {rec} |")
