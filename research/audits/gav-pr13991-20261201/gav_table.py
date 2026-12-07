"""Table for the PR 13991 comment, generated from the downloaded run artifacts (out-0, out-1)."""
import glob
import json
import os
import re
import sys

root = sys.argv[1]
runs = sorted(glob.glob(os.path.join(root, "out-*")))
ARMS = ("off", "auto", "explicit")


def load(run, arm):
    try:
        with open(os.path.join(run, f"row-{arm}.json")) as f:
            row = json.load(f)
    except OSError:
        row = None
    try:
        with open(os.path.join(run, f"info-{arm}.json")) as f:
            info = json.load(f)
    except OSError:
        info = None
    return row, info


data = {run: {arm: load(run, arm) for arm in ARMS} for run in runs}
for run in runs:
    print("RUN", run, open(os.path.join(run, "runner.txt")).read().split("\n")[1:3])
    print("    ", open(os.path.join(run, "BUILD-INFO.txt")).readline().strip())
    for arm in ARMS:
        row, info = data[run][arm]
        print("  ", arm, "row" if row else "NO ROW", "build_s", row and row.get("build_s"), "gav_build_s",
              row and row.get("gav_build_s"), "engine_version", info and info.get("engine_version"),
              "max_heap", info and info.get("max_heap_bytes"))
        if info:
            for key in ("views_default_limits", "views_raised_limit", "views_after_build"):
                if key in info:
                    print("     ", key, [{k: v.get(k) for k in ("name", "status", "nodeCount", "edgeCount",
                                                              "memoryUsageBytes", "buildDurationMs", "updateMode",
                                                              "propertyFilter", "vertexTypes")} for v in info[key]])
            for key in ("setting_gavAutoCreate", "default_max_edges", "raised_max_edges", "open_default_limits_s",
                        "open_raised_limit_s", "open_to_ready_s"):
                if key in info:
                    print("     ", key, info[key])
        log = os.path.join(run, f"log-{arm}.txt")
        if os.path.exists(log):
            for line in open(log, errors="replace"):
                if re.search(r"automatic Graph Analytical View|Exception|Error", line):
                    print("      LOG", line.strip()[:400])

queries = None
for run in runs:
    for arm in ARMS:
        row = data[run][arm][0]
        if row:
            qs = [k[:-7] for k in row if k.endswith("_p50_ms")]
            queries = qs if queries is None else [q for q in queries if q in qs] + [q for q in qs if q not in queries]

print()
print("| Query | " + " | ".join(f"{a} p50 ms" for a in ARMS) + " | answers |")
print("|---|" + "---:|" * len(ARMS) + "---|")
mismatches = []
for q in queries or []:
    cells = []
    digests = set()
    for arm in ARMS:
        vals = []
        for run in runs:
            row = data[run][arm][0]
            if not row or row.get(f"{q}_p50_ms") is None:
                vals.append("n/a")
                continue
            p50 = row[f"{q}_p50_ms"]
            vals.append(f"{p50:,.1f}" + ("*" if row.get(f"{q}_censored") else ""))
            digests.add(row.get(f"res_{q}_digest"))
        cells.append(" / ".join(vals))
    same = "equal" if len(digests) == 1 else f"DIFFER ({len(digests)})"
    if len(digests) != 1:
        mismatches.append(q)
    print(f"| `{q}` | " + " | ".join(cells) + f" | {same} |")
print()
print("iterations per query:", sorted({row.get(f"{q}_iters") for run in runs for arm in ARMS
                                         for row in [data[run][arm][0]] if row for q in queries}))
print("mismatches:", mismatches)
for q in mismatches:
    for run in runs:
        for arm in ARMS:
            row = data[run][arm][0]
            if row:
                print(q, run, arm, row.get(f"res_{q}_digest"), row.get(f"res_{q}_n"), row.get(f"res_{q}_sample"))
