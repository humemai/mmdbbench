#!/usr/bin/env python3
"""make_claims.py OCTOBER_STATUS OCTOBER_ROWS: writes claims.tsv, estimate.txt, october-cells.tsv, and october-digests.json of this kit.

  OCTOBER_STATUS  the mini's STATUS.txt of the October pass (the runner's `[i/n] <run_id> <wall>s (<cpus>) -> <status>` lines)
  OCTOBER_ROWS    a rows file of the October pass of 2026-10-17 (pin d36b4ca3a), for the answers of the same SurrealDB version

The cells, caps, and left-out cells come from groups-s.json and groups-m.json (make_groups.py). The thermal waits and the time a claim takes
outside its cells come from b4-claims-timing.txt (the claims of the comparator rerun kit b4). Read only apart from the four files written."""
import collections
import json
import math
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
status_path, rows_path = sys.argv[1:3]
studies = json.loads((HERE / "studies.json").read_text(encoding="utf-8"))


def group_of(k):
    (g,) = json.loads((HERE / f"groups-{k}.json").read_text(encoding="utf-8"))["groups"].values()
    return g


full, smoke = group_of("s"), group_of("m")

# October wall times of every cell, by day
cell_re = re.compile(r"^\s+\[\d+/\d+\] lifecycle_surrealdb_lifecycle_(\w+?)_(lc10k|lc100k|lc1m)_r(\d+) (\d+(?:\.\d+)?)s \(0-11\) -> (\S+)")
day_re = re.compile(r"^\[(20\d\d-\d\d-\d\d)T")
walls, day = collections.defaultdict(list), None
with open(status_path, errors="replace") as fh:
    for line in fh:
        m = day_re.match(line)
        if m:
            day = m.group(1)
        c = cell_re.match(line)
        if c:
            wl, scale, rep, wall, status = c.groups()
            walls[(f"lifecycle/{scale}/surrealdb_lifecycle/{wl}", day)].append((int(rep), float(wall), status))
(HERE / "october-cells.tsv").write_text(
    "cell\tday\trep\twall_s\tstatus\n" + "".join(f"{c}\t{d}\t{r}\t{w}\t{s}\n" for (c, d), v in sorted(walls.items()) for r, w, s in sorted(v)),
    encoding="utf-8")

digests = collections.defaultdict(set)
with open(rows_path, encoding="utf-8") as fh:
    for line in fh:
        r = json.loads(line)
        if r.get("backend") == "surrealdb_lifecycle" and r.get("engine_version") == full["engine_version"] and r.get("res_lifecycle_read_digest"):
            label = f"lifecycle/{r['scale']}/surrealdb_lifecycle/{r['workload']}"
            if r["workload"] not in full["unexpressible"] and label in full["expect_labels"]:
                digests[label].add(r["res_lifecycle_read_digest"])
assert all(len(v) == 1 for v in digests.values()), "October's repetitions disagree on an answer"
(HERE / "october-digests.json").write_text(json.dumps({k: min(v) for k, v in sorted(digests.items())}, indent=1) + "\n", encoding="utf-8")

timing = [x.split() for x in (HERE / "b4-claims-timing.txt").read_text(encoding="utf-8").splitlines()[1:] if x.strip()]
n_cells = sum(int(x[1]) for x in timing)
gate_per_cell = sum(int(x[4]) for x in timing) / n_cells
outside = statistics.median(int(x[2]) - int(x[3]) - int(x[4]) for x in timing)

VARIANTS = {"2026-09-28": ("2026-09-28", "2026-09-29"), "2026-10-17": ("2026-10-17", "2026-09-29")}


def wall_of(label, days):
    for d in days:
        if (label, d) in walls:
            return statistics.median(w for _, w, _ in walls[(label, d)]), d
    raise SystemExit(f"no October wall time for {label} on {days}")


def estimate(group, days, later):
    """(seconds of cell time, cells run, cells expected at their cap, cells whose time is from the fallback day)."""
    total, ran, capped, fallback = 0.0, 0, [], []
    for label in group["expect_labels"]:
        if label in group["left_out"]:
            continue
        wall, d = wall_of(label, days)
        cap = group["caps"][label]
        if later and wall > cap:
            continue   # repetition 1 ended at its cap, so rounds 2 and 3 skip the cell
        if wall > cap:
            capped.append(label)
        if d != days[0]:
            fallback.append(label)
        total += min(wall, cap)
        ran += 1
    return total, ran, capped, fallback


out = [f"thermal wait per cell, mean of the b4 claims: {gate_per_cell:.1f} s; time of a b4 claim outside its cells, median: {outside:.0f} s", ""]
hours = {}
for name, days in VARIANTS.items():
    out.append(f"cell times of {name} (cells missing that day: {days[1]}), clipped to this stage's caps")
    total_h = 0.0
    for key, group, later in (("pass 1", full, False), ("pass 2", full, True), ("pass 3", full, True), ("smoke", smoke, False)):
        secs, ran, capped, fallback = estimate(group, days, later)
        claim = secs + ran * gate_per_cell + outside
        hours[(name, key)] = math.ceil(claim / 3600 * 20) / 20   # up to the next 0.05 h
        if key != "smoke":
            total_h += claim / 3600
        out.append(f"  {key}: {ran} cells, cell time {secs / 60:.1f} min, claim {claim / 60:.1f} min"
                   + (f", at their cap: {', '.join(c.split('/')[1] + ' ' + c.split('/')[3] for c in capped)}" if capped else "")
                   + (f", {len(fallback)} cell times from {days[1]}" if fallback else ""))
    out.append(f"  three passes: {total_h:.2f} h")
out.append("")
near = []
for label in full["expect_labels"]:
    if label in full["left_out"]:
        continue
    got = {d: statistics.median(w for _, w, _ in v) for (c, d), v in walls.items() if c == label}
    if got and max(got.values()) > 0.75 * full["caps"][label]:
        near.append(f"{label}: cap {full['caps'][label]} s, October medians " + ", ".join(f"{d} {w:.0f} s" for d, w in sorted(got.items())))
out.append("cells over three quarters of their cap in October:")
out += ["  " + x for x in near]
(HERE / "estimate.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
print("\n".join(out))

head = ["order", "queue_call", "host", "lane", "cell_class", "memory_gb", "issue", "study", "out", "resource locks", "estimated hours (not a queue argument)",
        "note"]
mem = str(max(c["mem_gb"] for c in full["cells"]))
common = ["mini", "solo", "-", mem, "humemai/mmdbbench#211"]
high = "2026-10-17"
claims = [["1", "queue_add", *common, studies["m"], "m1-sdbsmoke", "-", f"{hours[(high, 'smoke')]:.2f}",
           "smoke of the SurrealDB lifecycle kit: 9 cells once (8 at lc10k, 1 at lc1m), solo lane, never a result"]]
for n in (1, 2, 3):
    note = f"SurrealDB 2.3.10 lifecycle cells at the 26.11.1 comparator pin, rep {n} of 3, solo lane, for the 26.12.1 landing"
    if n == 1:
        note += " (cells at their cap end the job as failed: expected)"
    claims.append([str(n + 1), "queue_add_many (after the smoke is judged OK)", *common, studies["s"], f"s{n}-sdblife", "-",
                   f"{hours[(high, f'pass {n}')]:.2f}", note])
for c in claims:
    assert len(c[-1]) <= 200 and ";" not in c[-1], c[-1]
(HERE / "claims.tsv").write_text("".join("\t".join(x) + "\n" for x in [head, *claims]), encoding="utf-8")
print("wrote claims.tsv estimate.txt october-cells.tsv october-digests.json")
