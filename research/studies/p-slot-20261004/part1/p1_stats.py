"""p1_stats.py: the repetitions rule (HUNT-PLAN 2026-10-04) on part 1's kept runs (out/runs.jsonl, last attempt of each
(arm, rep)): per comparison n per arm, ratio of medians, bootstrap 95% interval (10,000 resamples, seed 1), and the
two-sided Mann-Whitney U p. Writes out/stats.txt. Run: uv run --no-project --no-config --with numpy --with scipy python p1_stats.py"""
import json
import os

import numpy as np
from scipy.stats import mannwhitneyu

HERE = os.path.dirname(os.path.abspath(__file__))
kept = {}
for line in open(os.path.join(HERE, "out", "runs.jsonl")):
    r = json.loads(line)
    kept[(r["arm"], r["rep"])] = r
assert all(r["clean"] and r["rc"] == 0 and r["results"] for r in kept.values()), "a kept cell is not clean"


def vals(arm, key):
    return np.array([r["results"][-1][key] for (a, _), r in sorted(kept.items()) if a == arm])


rng = np.random.default_rng(1)
out = ["comparison | n per arm | ratio of medians | bootstrap 95% interval | Mann-Whitney U p (two-sided)"]


def cmp(label, a, b):
    ra = np.median(a) / np.median(b)
    bo = np.median(rng.choice(a, (10000, len(a))), axis=1) / np.median(rng.choice(b, (10000, len(b))), axis=1)
    lo, hi = np.percentile(bo, [2.5, 97.5])
    p = mannwhitneyu(a, b, alternative="two-sided").pvalue
    out.append(f"{label} | {len(a)} / {len(b)} | {ra:.2f} | [{lo:.2f}, {hi:.2f}] | {p:.2g}")


for b in ("b1", "b3", "b4", "b8"):
    cmp(f"load s, seq-{b} / par-{b}", vals(f"seq-{b}", "load_s"), vals(f"par-{b}", "load_s"))
cmp("load s, par-b8 / par-b1", vals("par-b8", "load_s"), vals("par-b1", "load_s"))
cmp("load s, seq-b1 / par-b8", vals("seq-b1", "load_s"), vals("par-b8", "load_s"))
for s in ("default", "partitioned"):
    cmp(f"keyed load s, kseq-{s} / kpar-{s}", vals(f"kseq-{s}", "load_s"), vals(f"kpar-{s}", "load_s"))
cmp("keyed load s, kpar-default / kpar-partitioned", vals("kpar-default", "load_s"), vals("kpar-partitioned", "load_s"))
cmp("keyed load s, kseq-default / kseq-partitioned", vals("kseq-default", "load_s"), vals("kseq-partitioned", "load_s"))
cmp("keyed lookup p50 us, kpar-default / kpar-partitioned", vals("kpar-default", "lookup_p50_us"), vals("kpar-partitioned", "lookup_p50_us"))
cmp("keyed lookup p50 us, kseq-default / kseq-partitioned", vals("kseq-default", "lookup_p50_us"), vals("kseq-partitioned", "lookup_p50_us"))
open(os.path.join(HERE, "out", "stats.txt"), "w").write("\n".join(out) + "\n")
print("\n".join(out))
