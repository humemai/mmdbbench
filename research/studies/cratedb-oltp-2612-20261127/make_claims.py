#!/usr/bin/env python3
"""make_claims.py OLD_ROWS.jsonl EXPERIMENTS PULLED: writes claims.tsv of this kit and prints where its hours come from. Read only apart from that.

  OLD_ROWS     the rows file of the 6.4.6 transaction chain of 2026-11-14 (tpch1 and tpch10, relaxed and strict, in run order)
  EXPERIMENTS  a checkout's experiments/ folder (the 6.4.6 analytics rows are in results/runs_paper.csv)
  PULLED       the folder holding s1-crate/ and s2-crate/ of kit b4 (6.4.7 analytics rows, SUMMARY.txt, lane-evidence.json)

Wall time of a 6.4.6 cell: from its row's start stamp to the next row's start stamp, less the thermal wait before the next cell. The 6.4.7 load is
taken longer by what the analytics cells showed. A claim adds what the b4 claims took outside their cell."""
import csv
import datetime
import glob
import json
import math
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
old_path, exp, pulled = sys.argv[1:4]
studies = json.loads((HERE / "studies.json").read_text(encoding="utf-8"))
rows = [json.loads(x) for x in open(old_path, encoding="utf-8") if x.strip()]
wall = {"relaxed": [], "strict": []}
load646 = []
for a, b in zip(rows, rows[1:]):
    if a["scale"] != "tpch1":
        continue
    t = [datetime.datetime.fromisoformat(r["ts_utc"]) for r in (a, b)]
    wall[a["durability_class"]].append((t[1] - t[0]).total_seconds() - float(b.get("precell_gate_wait_s") or 0))
for r in rows:
    if r["scale"] == "tpch1":
        load646.append(float(r["build_s"]))
olap646 = [float(r["build_s"]) for r in csv.DictReader(open(f"{exp}/results/runs_paper.csv", encoding="utf-8"))
           if (r["backend"], r["scale"], r["workload"], r["engine_version"]) == ("cratedb_tpc", "tpch1", "olap", "CrateDB 6.4.6")]
olap647 = [json.loads(x)["build_s"] for p in sorted(glob.glob(f"{pulled}/s*-crate/results/runs_page_*.jsonl")) for x in open(p, encoding="utf-8")]
outside, gates = [], []
for d in sorted(glob.glob(f"{pulled}/s*-crate")):
    ev = json.load(open(f"{d}/lane-evidence.json", encoding="utf-8"))
    cell = sum(int(m) for m in re.findall(r" t=(\d+)s ", open(f"{d}/SUMMARY.txt", encoding="utf-8").read()))
    outside.append(ev["sampled_s"] - cell)
for r in rows:
    if r["scale"] == "tpch1":
        gates.append(float(r.get("precell_gate_wait_s") or 0))
extra = statistics.median(olap647) - statistics.median(olap646)
cells = {c: statistics.median(v) for c, v in wall.items()}
claim_646 = cells["relaxed"] + cells["strict"]
claim_647 = claim_646 + 2 * extra + max(outside)
hours = math.ceil(claim_647 / 3600 * 20) / 20     # up to the next 0.05 h
print(f"load time of the six 6.4.6 cells (build_s only): {sum(load646):.0f} s = {sum(load646) / 60:.1f} min")
print(f"6.4.6 cell wall time, median of {len(wall['relaxed'])} and {len(wall['strict'])}: relaxed {cells['relaxed']:.0f} s, strict {cells['strict']:.0f} s; "
      f"six cells {3 * claim_646:.0f} s = {3 * claim_646 / 60:.1f} min")
print(f"analytics load, tpch1: 6.4.6 {sorted(olap646)} s, 6.4.7 {sorted(olap647)} s: {extra:+.0f} s a load "
      f"({extra / statistics.median(olap646) * 100:+.0f} percent)")
print(f"b4 claim time outside the cell: {', '.join(f'{x:.0f}' for x in outside)} s; thermal waits before the 6.4.6 tpch1 cells: "
      f"{', '.join(f'{g:.0f}' for g in gates)} s")
print(f"one claim on 6.4.7, estimated: {claim_647:.0f} s = {claim_647 / 3600:.2f} h, queued as {hours:.2f} h; smoke and three rounds "
      f"{4 * claim_647 / 3600:.2f} h; the six cells of the rounds {3 * (claim_646 + 2 * extra) / 60:.1f} min")
head = ["order", "queue_call", "host", "lane", "cell_class", "memory_gb", "issue", "study", "out", "resource locks", "estimated hours (not a queue argument)",
        "note"]
common = ["mini", "solo", "-", "16", "humemai/mmdbbench#202"]
claims = [["1", "queue_add", *common, studies["m"], "m1-crsmoke", "-", f"{hours:.2f}",
           "smoke of the CrateDB transaction kit: both tpch1 cells once on 6.4.7, solo lane, never a result"]]
for n in (1, 2, 3):
    claims.append([str(n + 1), "queue_add_many (after the smoke is judged OK)", *common, studies["s"], f"s{n}-crateoltp", "-", f"{hours:.2f}",
                   f"CrateDB 6.4.7 documents transaction cells, relaxed and strict, rep {n} of 3, solo lane, for the 26.12.1 landing"])
(HERE / "claims.tsv").write_text("".join("\t".join(x) + "\n" for x in [head, *claims]), encoding="utf-8")
print("wrote claims.tsv")
