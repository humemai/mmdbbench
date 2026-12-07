"""Markdown tables for SUMMARY.md from out/runs.jsonl and each run's stdout.log/samples.tsv.

Every attempt is a memory observation (a re-run exists for the timing rule; host swap-in does not change what the
container's own JVM touches), so the memory table uses every attempt; the timing table uses the attempt each cell kept
(the clean one when there is one, else the last) and says how many were clean."""
import json
import os
import re
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("P2_OUT", "out"))


def load(label):
    snaps, times = {}, {}
    for line in open(os.path.join(OUT, label, "stdout.log")):
        if line.startswith("SNAP "):
            s = json.loads(line[5:])
            snaps[s["phase"]] = s
        elif line.startswith("TIME "):
            p = line.split()
            m = re.search(r"p50 ([0-9.]+) ms", line)
            times[p[1]] = float(m.group(1)) if m else float(p[2])
    peak = 0
    with open(os.path.join(OUT, label, "samples.tsv")) as f:
        next(f)
        for line in f:
            peak = max(peak, int(line.split()[1]))
    return snaps, times, peak / 1048576


def hrss(s):
    return float(re.search(r"rss ([0-9.]+) MiB", s["heap_mapping"]).group(1))


def old_used(s):
    return float(re.search(r"used ([0-9.]+)", s["pools_mib"]["G1 Old Gen"]).group(1))


def old_comm(s):
    return float(re.search(r"committed ([0-9.]+)", s["pools_mib"]["G1 Old Gen"]).group(1))


def med(xs):
    xs = sorted(xs)
    return f"{statistics.median(xs):,.0f} ({xs[0]:,.0f}-{xs[-1]:,.0f})" if len(xs) > 1 else f"{xs[0]:,.0f}"


runs = [json.loads(l) for l in open(os.path.join(OUT, "runs.jsonl"))]
names = {("base", "oct"): "pin 417314c18", ("base", "98a1"): "main 98a1fd8134",
         ("nosplit", "98a1"): "main, pagesPerUnit=0"}
groups = {}
for r in runs:
    label = os.path.basename(os.path.dirname(r["log"]))
    if not os.path.exists(os.path.join(OUT, label, "samples.tsv")):
        continue
    groups.setdefault((r["jdk"], r.get("tag", ""), r["variant"], r["lib"]), []).append((r, label))
print("| JDK | arm | runs | peak anon MiB | heap RSS at index | heap RSS after q6 | heap RSS after top parts | "
      "old gen used / committed after top parts | non-heap anon after top parts | threads (peak) |")
print("|---|---|---|---|---|---|---|---|---|---|")
for key in sorted(groups):
    jdk, tag, variant, lib = key
    data = [load(label) for _, label in groups[key]]
    print(f"| {jdk} | {names[(variant, lib)]}{' ' + tag.strip('-') if tag else ''} | {len(data)} | {med([p for _, _, p in data])} | "
          f"{med([hrss(s['index']) for s, _, _ in data])} | {med([hrss(s['query_q6']) for s, _, _ in data])} | "
          f"{med([hrss(s['query_top_parts']) for s, _, _ in data])} | "
          f"{med([old_used(s['query_top_parts']) for s, _, _ in data])} / {med([old_comm(s['query_top_parts']) for s, _, _ in data])} | "
          f"{med([s['query_top_parts']['rss_anon_mib'] - hrss(s['query_top_parts']) for s, _, _ in data])} | "
          f"{med([s['closed']['threads_peak'] for s, _, _ in data])} |")
print()
print("| JDK | arm | cells (clean) | ingest s | index s | Q1 p50 ms | Q6 | top parts | ship mode | by month |")
print("|---|---|---|---|---|---|---|---|---|---|")
for key in sorted(groups):
    jdk, tag, variant, lib = key
    kept = {}
    for r, label in groups[key]:
        if r["rep"] not in kept or (r["clean"] and not kept[r["rep"]][0]["clean"]) or not kept[r["rep"]][0]["clean"]:
            kept[r["rep"]] = (r, label)
    data = [load(label)[1] for _, label in kept.values()]
    nclean = sum(1 for r, _ in kept.values() if r["clean"])
    print(f"| {jdk} | {names[(variant, lib)]}{' ' + tag.strip('-') if tag else ''} | {len(kept)} ({nclean}) | " + " | ".join(
        med([t[k] for t in data]) for k in ("ingest_lineitem", "index", "q1", "q6", "top_parts", "ship_mode", "by_month")) + " |")
