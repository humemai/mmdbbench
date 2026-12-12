"""score.py OUTDIR: the memory staircase per engine from OUTDIR/rows.jsonl. Descriptive only: median over valid runs, with min and max. Prints markdown.
A figure is UNSTABLE when (max - min) / median > 0.10. Numbers for the issue are taken from this output by script, never typed."""

import json
import statistics
import sys

STAGES = ["start", "import", "create", "rows1", "count", "rows2", "points", "close"]
LABEL = {
    "start": "python started",
    "import": "imported the engine",
    "create": "created an empty database",
    "rows1": "inserted the first rows",
    "count": "one count query",
    "rows2": "inserted the other rows",
    "points": "point queries",
    "close": "closed the database",
}
ORDER = ["python", "sqlite", "duckdb", "arcadedb-native", "arcadedb-jvm"]
rows = [json.loads(ln) for ln in open(sys.argv[1] + "/rows.jsonl") if ln.strip()]
by = {}
for r in rows:
    by.setdefault(r["run"], []).append(r)
engines = [e for e in ORDER if e in by]
print("valid runs per engine: " + ", ".join(f"{e} {len(by[e])}" for e in engines))
for key, title in (
    ("VmRSS", "resident set size (RSS), MiB, median [min, max]"),
    ("RssAnon", "anonymous memory (RssAnon), MiB, median [min, max]"),
):
    print(f"\n### {title}\n")
    print("| stage | " + " | ".join(engines) + " |")
    print("|---|" + "---:|" * len(engines))
    for s in STAGES:
        cells = []
        for e in engines:
            v = [r["stages"][s][key] / 1024 for r in by[e]]
            m = statistics.median(v)
            flag = " UNSTABLE" if m > 0 and (max(v) - min(v)) / m > 0.10 else ""
            cells.append(f"{m:.1f} [{min(v):.1f}, {max(v):.1f}]{flag}")
        print(f"| {LABEL[s]} | " + " | ".join(cells) + " |")
print("\n### peak resident (VmHWM at the end), MiB, median [min, max]; and over the python row\n")
base = statistics.median([r["stages"]["close"]["VmHWM"] / 1024 for r in by["python"]]) if "python" in by else 0.0
print("| engine | peak | over python |")
print("|---|---:|---:|")
for e in engines:
    v = [r["stages"]["close"]["VmHWM"] / 1024 for r in by[e]]
    m = statistics.median(v)
    print(f"| {e} | {m:.1f} [{min(v):.1f}, {max(v):.1f}] | {m - base:.1f} |")
print("\n### seconds from the start of the work to each stage, median (not a speed result)\n")
print("| stage | " + " | ".join(engines) + " |")
print("|---|" + "---:|" * len(engines))
for s in STAGES[1:]:
    print(
        f"| {LABEL[s]} | "
        + " | ".join(f"{statistics.median([r['secs'][s] for r in by[e]]):.2f}" for e in engines)
        + " |"
    )
