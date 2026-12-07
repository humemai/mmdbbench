"""Summarize part 1: per arm, the kept attempt of every rep (the last attempt, which is the clean one when any was),
p50 and range of load seconds, rows/s, lookups, and the run conditions. Writes out/summary.txt."""
import json
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
runs = [json.loads(l) for l in open(os.path.join(HERE, "out", "runs.jsonl"))]
kept = {}
for r in runs:
    kept[(r["arm"], r["rep"])] = r  # the last attempt of each (arm, rep) wins
arms = ["seq-b1", "par-b1", "seq-b3", "par-b3", "seq-b4", "par-b4", "seq-b8", "par-b8",
        "kseq-default", "kpar-default", "kseq-partitioned", "kpar-partitioned"]
lines = []
engine = None
p50 = {}
for arm in arms:
    rs = [kept[k] for k in sorted(kept) if k[0] == arm]
    res = [r["results"][-1] for r in rs if r["results"]]
    if not res:
        continue
    engine = res[0]["engine"]
    loads = sorted(x["load_s"] for x in res)
    p50[arm] = statistics.median(loads)
    look = [x["lookup_p50_us"] for x in res if x["lookup_p50_us"] is not None]
    clean = sum(1 for r in rs if r["clean"])
    strict = sum(1 for r in rs if r["strict_clean"])
    freq = [statistics.mean(r["freq_mhz_mean_0_3"]) for r in rs if r["freq_mhz_mean_0_3"]]
    temps = [r["pkg_temp_max_c"] for r in rs if r["pkg_temp_max_c"] is not None]
    lines.append(
        f"{arm:17s} n={len(res)} load p50 {p50[arm]:6.2f} s (range {loads[0]:.2f}-{loads[-1]:.2f}) "
        f"rows/s p50 {statistics.median(x['rows_per_s'] for x in res):>9,.0f}"
        + (f"  lookup p50 {statistics.median(look):.1f} us (range {min(look):.1f}-{max(look):.1f})" if look else "")
        + f"  per_bucket {res[0]['per_bucket']}  level {res[0]['parallel_level']}"
        + f"  clean {clean}/{len(rs)} strict {strict}/{len(rs)}  cores0-3 MHz mean {statistics.mean(freq):.0f} "
          f"(range {min(freq):.0f}-{max(freq):.0f})  pkg max {max(temps):.0f} C")
ratios = []
for b in ("b1", "b3", "b4", "b8"):
    if f"seq-{b}" in p50 and f"par-{b}" in p50:
        ratios.append(f"{b}: sequential/parallel {p50[f'seq-{b}'] / p50[f'par-{b}']:.2f}x")
for s in ("default", "partitioned"):
    if f"kseq-{s}" in p50 and f"kpar-{s}" in p50:
        ratios.append(f"keyed {s}: sequential/parallel {p50[f'kseq-{s}'] / p50[f'kpar-{s}']:.2f}x")
if "kpar-default" in p50 and "kpar-partitioned" in p50:
    ratios.append(f"keyed parallel: default/partitioned {p50['kpar-default'] / p50['kpar-partitioned']:.2f}x")
if "kseq-default" in p50 and "kseq-partitioned" in p50:
    ratios.append(f"keyed sequential: default/partitioned {p50['kseq-default'] / p50['kseq-partitioned']:.2f}x")
if "seq-b1" in p50:
    ratios.append("vs seq-b1: " + ", ".join(f"{a} {p50['seq-b1'] / p50[a]:.2f}x" for a in arms[:8] if a in p50))
attempts = len(runs)
out = [f"engine: {engine}", f"records: {attempts} attempts, {len(kept)} kept (arm, rep) cells", ""] + lines + [""] + ratios
open(os.path.join(HERE, "out", "summary.txt"), "w").write("\n".join(out) + "\n")
print("\n".join(out))
