#!/usr/bin/env python3
"""inventory.py SOLO OUT.json [--rounds N]: one record per cell of the parallel pass (humemai/mmdbbench#195), from the solo runs alone.

SOLO is the folder fetch_solo.sh writes: SOLO/<study>/s<k>-<group>/{SUMMARY.txt,results/,lane-samples.jsonl} and, for the rerun study, the dense
second-pass files in SOLO/<study>/cmp/dense_mp5_small_*/. Nothing here reads a parallel run, so every rule that depends on this file is fixed
before the first one.

Per cell: the wall seconds of each solo repetition, the memory footprint (the caps of its containers), the decision metrics and their solo values,
four load measures (memory in use, bytes moved per second, busy cores, package temperature) and the neighbour class made from them. A cell with no
figure to compare, or too large to share the host, is listed under `left_out` with the reason."""
import argparse
import glob
import json
import math
import os
import re
import statistics
from datetime import datetime

STUDIES = {"b5": "cmp-small-2612-s-20261130-b5", "crate": "cmp-crateoltp-2612-s-20261130-b2", "sdblife": "cmp-sdblife-2611-s-20261130-b2"}
HOST_GB = 61.0              # `free -g` on the mini
PAIR_BUDGET_GB = 48.0       # memory_gb of the solo lane: the caps of two cells running together must fit in it
HALF_HOST_GB = HOST_GB / 2  # a cell whose containers may take more than this never shares the host
LINE = re.compile(r"^(PASS|FAIL|TIMEOUT|SKIP) (\S+/\S+/\S+/.+?) rep=(\d+)(?: rc=\S+ t=(\d+)s)?")
HIGHER_IS_BETTER = re.compile(r"(_ops_per_s|^qps)$")
CLASSES = ("memory", "disk", "compute", "heat", "light")


def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def decision_keys(lane, workload, row):
    """The metrics of one row that decide: central latencies, throughputs and the load time. Tails (p95, p99), cold and warm copies, beam sweeps and
    counters are left to the report."""
    keys = []
    if row.get("lifecycle_situation_unexpressible"):
        return keys   # declared as something the engine cannot build: nothing timed to compare
    for k, v in row.items():
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0:
            continue
        if k.startswith(("cold_", "warm_", "ef", "matched_", "mem_", "host_")) and k != "cold_open_ms":
            continue
        if k == "build_s" or HIGHER_IS_BETTER.search(k):
            keys.append(k)
        elif lane == "lifecycle":
            if k.endswith("_session_ms") or k == "cold_open_ms":
                keys.append(k)
        elif lane == "l1tpc" and workload == "olap":
            if k.endswith("_ms") and not k.endswith(("_p95_ms", "_p99_ms", "_mean_ms", "_min_ms", "_max_ms")):
                keys.append(k)
        elif k.endswith("_p50_ms"):
            keys.append(k)
    return sorted(keys)


def censored(key, row):
    """A latency that stands at the query's own server limit is a bound, not a figure."""
    stem = re.sub(r"_(p50_)?ms$", "", key)
    limit = row.get(stem + "_server_limit_s")
    return bool(limit) and key.endswith("_ms") and row[key] >= 999.0 * limit


def footprint_gb(rows):
    """What the cell's containers may take: the server side's cap (or the one container's) plus the driver's cap beside a served engine."""
    out = []
    for r in rows:
        served = r.get("topology") == "client_server"
        server = r.get("server_mem_cap_g") or float(str(r.get("mem_cap", "0g")).rstrip("g"))
        client = float(str(r.get("client_mem_cap") or "0g").rstrip("g")) if served else 0.0
        out.append(float(server) + client)
    return max(out)


def temp_in_window(samples, start, seconds):
    got = [c for t, c in samples if start <= t <= start + seconds + 5]
    if not got and samples:
        got = [min(samples, key=lambda s: abs(s[0] - start))[1]]
    return statistics.mean(got) if got else None


def collect(solo, rounds):
    cells = {}
    for study, name in STUDIES.items():
        base = os.path.join(solo, name)
        for claim in sorted(glob.glob(os.path.join(base, "s[1-9]-*"))):
            m = re.match(r"s(\d)-(.+)$", os.path.basename(claim))
            rnd, group = int(m.group(1)), m.group(2)
            if rnd > rounds:
                continue
            rows = []
            for f in glob.glob(os.path.join(claim, "results", "*.jsonl")):
                overlay = os.path.basename(f).startswith("mp_rows")
                rows += [dict(r, _overlay=overlay) for r in read_jsonl(f)]
            samples = []
            sp = os.path.join(claim, "lane-samples.jsonl")
            if os.path.exists(sp):
                samples = [(s["t"], s["pkg_c"]) for s in read_jsonl(sp) if s.get("pkg_c") is not None]
            with open(os.path.join(claim, "SUMMARY.txt"), encoding="utf-8") as fh:
                lines = [LINE.match(x) for x in fh]
            for ln in filter(None, lines):
                verdict, label, rep, secs = ln.group(1), ln.group(2), int(ln.group(3)), ln.group(4)
                c = cells.setdefault(f"{label}", {"id": label, "study": study, "group": group, "runs": {}, "verdicts": {}})
                c["verdicts"][rep] = verdict
                if verdict != "PASS":
                    continue
                lane, scale, backend, workload = label.split("/", 3)
                overlay = workload.endswith(" multipass")
                strict = workload.endswith(" strict")
                wl = workload.replace(" multipass", "").replace(" strict", "")
                mine = [r for r in rows if r["_overlay"] == overlay and r.get("lane") == lane and r.get("scale") == scale and r.get("backend") == backend
                        and r.get("workload", wl) == wl and r.get("rep") == rep and (r.get("durability_class") == "strict") == strict]
                if not mine:
                    raise SystemExit(f"{claim}: PASS line for {label} rep {rep} without a row")
                row = mine[-1]
                run = {"wall_s": int(secs), "rows": mine, "metrics": {}}
                if overlay:
                    stem = os.path.basename(row.get("driver_out") or "")
                    found = glob.glob(os.path.join(base, "cmp", "dense_mp5_small_*", stem)) if stem else []
                    if not found:
                        raise SystemExit(f"{claim}: no second-pass file {stem!r} for {label} rep {rep}")
                    with open(found[0], encoding="utf-8") as fh:
                        passes = json.load(fh)
                    run["metrics"]["p50"] = statistics.median(p["p50"] for p in passes)
                else:
                    for k in decision_keys(lane, wl, row):
                        if not censored(k, row):
                            run["metrics"][k] = row[k]
                busy = row.get("cpu_usec_sum")
                if busy is None:
                    busy = (row.get("server_cpu_usec") or 0) + (row.get("client_cpu_usec") or 0)
                wall = max(1, int(secs))
                start = datetime.fromisoformat(row["ts_utc"]).timestamp() if row.get("ts_utc") else None
                run["load"] = {"memory": row.get("peak_mib_sum"), "disk": None if row.get("io_write_mib_sum") is None else
                               (row.get("io_write_mib_sum", 0) + row.get("io_read_mib_sum", 0)) / wall,
                               "compute": busy / 1e6 / wall if busy else None,
                               "heat": temp_in_window(samples, start, wall) if start else None}
                c["runs"][rep] = run
    return cells


def finish(cells, rounds):
    kept, out = [], []
    for label, c in sorted(cells.items()):
        runs = c.pop("runs")
        if not runs:
            c["reason"] = "no solo figure: " + ", ".join(f"round {k} {v}" for k, v in sorted(c["verdicts"].items()))
            out.append(c)
            continue
        c["footprint_gb"] = footprint_gb([r for x in runs.values() for r in x["rows"]])
        keys = set.intersection(*[set(x["metrics"]) for x in runs.values()])
        c["metrics"] = {k: {"higher_is_better": bool(HIGHER_IS_BETTER.search(k)), "solo": {r: runs[r]["metrics"][k] for r in sorted(runs)}} for k in sorted(keys)}
        c["wall_s"] = {r: runs[r]["wall_s"] for r in sorted(runs)}
        c["load"] = {}
        for k in ("memory", "disk", "compute", "heat"):
            vals = [x["load"][k] for x in runs.values() if x["load"][k] is not None]
            c["load"][k] = round(statistics.median(vals), 3) if vals else None
        if c["footprint_gb"] > HALF_HOST_GB:
            c["reason"] = f"memory: its containers may take {c['footprint_gb']:.0f} GB, more than half of the host's {HOST_GB:.0f} GB"
            out.append(c)
        elif not keys:
            c["reason"] = "no decision metric in its rows (nothing timed to compare)"
            out.append(c)
        else:
            c["solo_rounds"] = sorted(runs)
            c["median_wall_s"] = statistics.median(c["wall_s"].values())
            kept.append(c)
    assign_classes(kept)
    return kept, out


def assign_classes(kept):
    """Five neighbour classes of equal size. A cell's rank on each of the four measures is its percentile among the kept cells; pairs (cell, class) are
    taken from the highest rank down while the class has room; the cells left over are `light`. So a class names what the cell is high in, relative
    to the others, and the schedule can give every cell one neighbour of each class."""
    n = len(kept)
    quota = {k: n // 5 + (1 if i < n % 5 else 0) for i, k in enumerate(CLASSES)}
    ranks = []
    for k in CLASSES[:-1]:
        # disk: a cell whose writes wait for the disk at commit ranks above every other (the pilot's rule, #164), then bytes moved per second
        order = sorted(kept, key=lambda c: (k == "disk" and c["id"].endswith("/oltp strict"),
                                            c["load"][k] if c["load"][k] is not None else -math.inf, c["id"]))
        for i, c in enumerate(order):
            c.setdefault("rank", {})[k] = round((i + 0.5) / n, 4)
    for c in kept:
        ranks += [(c["rank"][k], k, c["id"], c) for k in CLASSES[:-1]]
    for _, k, _, c in sorted(ranks, key=lambda x: (-x[0], x[1], x[2])):
        if "class" not in c and quota[k] > 0:
            c["class"] = k
            quota[k] -= 1
    for c in kept:
        c.setdefault("class", "light")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("solo")
    ap.add_argument("out")
    ap.add_argument("--rounds", type=int, default=3)
    a = ap.parse_args(argv)
    kept, left = finish(collect(a.solo, a.rounds), a.rounds)
    seen = {r for c in kept for r in c["solo_rounds"]}
    doc = {"solo_rounds_read": sorted(seen), "host_gb": HOST_GB, "pair_budget_gb": PAIR_BUDGET_GB, "cells": kept, "left_out": left}
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
        fh.write("\n")
    per = {s: sum(1 for c in kept if c["study"] == s) for s in STUDIES}
    print(f"cells in the pass: {len(kept)} {per}; left out: {len(left)}; solo rounds read: {sorted(seen)}")
    for k in CLASSES:
        print(f"  class {k:8} {sum(1 for c in kept if c['class'] == k):3} cells")
    for c in left:
        print(f"  left out {c['id']}: {c['reason']}")
    short = [c["id"] for c in kept if len(c["solo_rounds"]) < a.rounds]
    if short:
        print(f"  cells with fewer than {a.rounds} solo rounds so far: {len(short)}")
    print(f"  median solo wall per round, all cells of the pass: {sum(c['median_wall_s'] for c in kept) / 3600:.2f} h")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
