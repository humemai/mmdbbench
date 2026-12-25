"""The dry run of the kit (humemai/mmdbbench#794): every cell of the pass with its estimated hours and memory, and the totals. Nothing starts.

    uv run --no-project python -I dry_run.py HARNESS_EXPERIMENTS OUT.tsv LANE=WORK_FOLDER[,LANE=WORK_FOLDER...] [--old LANE=rows.jsonl ...] [--vector schedule.json]

Reads what the lanes' own `plan` wrote (WORK/schedule.json: the cells, the runs each needs, the cap) and peaks.json (learned or reused peaks), never the stores. Per cell:
  memory   ceil(1.2 x learned peak) in MiB, never above the cap, when the cell has a peak; else the cap (it is calibrated first, at the first cap, by the pass)
  wall     the median `wall_s` of the valid calibration rows of the same cell in the stopped run's rows (--old), basis `cell`; else the median of its lane, basis `lane`; else of every lane, basis `all`
  hours    runs needed (3, 5 when spread) x wall
  part     `clients` for an 8-client cell (the second part of the pass, `mixed-par-clients`, #898), else `one`
Key-value: the old rows were made before the 2 minute limit (#792), so a row of the key-value lane has its timed part (`total_s` of the row) cut to the registered `TIMED_LIMIT_S` of the harness's `key_value_cells.py`
  before its wall time is used: wall = wall_s - max(0, total_s - limit). The cap applies to every old key-value row, the printed line says how many rows it changed and the hours it took off. A row with no `total_s` is used as it is.
Totals: run-hours of the pass at 3 runs and at 5 runs per cell, and the wall hours at 1 and at 2 cells running at a time (the sum divided by the packing level: a lower bound, it ignores that the
memory budget may not hold two). Worker-hours are printed per part too: divide the one-client part and the 8-client part each by its own number of workers. The figures are estimates from the stopped run's rows; the pass measures its own.
"""

import json
import math
import os
import statistics
import sys


def main(argv):
    exp, out = argv[0], argv[1]
    lanes, olds, vector = {}, {}, None
    i = 2
    while i < len(argv):
        a = argv[i]
        if a == "--old":
            k, _, v = argv[i + 1].partition("=")
            olds[k] = v
            i += 2
        elif a == "--vector":
            vector = argv[i + 1]
            i += 2
        else:
            for part in a.split(","):
                k, _, v = part.partition("=")
                lanes[k] = v
            i += 1
    for d in (exp, os.path.join(exp, "table_lanes")):
        sys.path.insert(0, d)
    import table_core as core

    sys.path.insert(0, os.path.join(exp, "key_value_lane"))
    import key_value_cells as kvc

    limit, capped, cut_s = kvc.TIMED_LIMIT_S, 0, 0.0

    walls = {}
    for lane, path in olds.items():
        for line in open(path):
            r = json.loads(line)
            if r.get("valid") and r.get("wall_s"):
                w = r["wall_s"]
                t = r.get("total_s") or (r.get("metrics") or {}).get("total_s")
                if lane == "kv" and t and t > limit:  # the timed part of an old row ran every operation: cap it at the registered limit
                    w = max(w - (t - limit), 0.0)
                    capped += 1
                    cut_s += r["wall_s"] - w
                walls.setdefault(lane, {}).setdefault(core.cell_id(r), []).append(w)
    med = {lane: {c: statistics.median(v) for c, v in d.items()} for lane, d in walls.items()}
    lane_med = {lane: statistics.median(d.values()) for lane, d in med.items() if d}
    all_med = statistics.median(lane_med.values()) if lane_med else None
    rows, nopeak = [], set()

    def wall_of(lane, cell):
        if cell in med.get(lane, {}):
            return med[lane][cell], "cell"
        if lane in lane_med:
            return lane_med[lane], "lane"
        return all_med, "all"

    for lane, work in lanes.items():
        sch = json.load(open(os.path.join(work, "schedule.json")))
        pk = os.path.join(work, "peaks.json")
        peaks = json.load(open(pk)) if os.path.exists(pk) else {}
        cap = sch["peaks_mb"]
        for c, n in sorted(sch["needed"].items()):
            orig = c[:-3] if c.endswith("~aa") else c
            mem = min(cap[c], math.ceil(1.2 * peaks[orig])) if orig in peaks else cap[c]
            if orig not in peaks:
                nopeak.add((lane, c))
            w, basis = wall_of(lane, orig)
            rows.append((lane, c, c.split("/", 1)[0], n, mem, w, basis))
    if vector:
        vs = json.load(open(vector))
        for c in sorted(vs["cells"] + [vs["control"]["copy"]]):
            w, basis = wall_of("vector", c)
            rows.append(("vector", c, c.split("/", 1)[0], vs["needed"], None, w, basis if basis != "cell" else "lane"))
    with open(out, "w") as fh:
        fh.write("lane\tcell\tengine\truns\tmemory_mib\twall_s\tbasis\thours_at_runs\tpart\n")
        for lane, c, b, n, mem, w, basis in rows:
            h = (n * w / 3600) if w else ""
            part = "clients" if core.is_client_cell(c) else "one"
            fh.write(f"{lane}\t{c}\t{b}\t{n}\t{'' if mem is None else mem}\t{'' if w is None else round(w, 1)}\t{basis}\t{'' if h == '' else round(h, 3)}\t{part}\n")
    tot3 = sum(3 * w for *_, w, _ in [(r[0], r[5], r[6]) for r in rows] if w) / 3600
    tot5 = sum(5 * w for *_, w, _ in [(r[0], r[5], r[6]) for r in rows] if w) / 3600
    per = {}
    for lane, c, b, n, mem, w, basis in rows:
        per[lane] = per.get(lane, 0) + (n * w / 3600 if w else 0)
    print(f"cells {len(rows)}; wall unknown for {sum(1 for r in rows if r[5] is None)}; basis counts {dict((k, sum(1 for r in rows if r[6] == k)) for k in ('cell', 'lane', 'all'))}")
    print(f"key-value old rows capped at the timed limit of {limit} s: {capped} rows, {cut_s / 3600:.1f} run-hours taken off their wall times")
    print("run-hours per lane at the runs the schedule asks: " + ", ".join(f"{k} {v:.1f}" for k, v in sorted(per.items())))
    for part in ("one", "clients"):
        mine = [r for r in rows if core.is_client_cell(r[1]) == (part == "clients")]
        hours = sum(r[5] for r in mine if r[5]) / 3600
        print(f"worker-hours of the part `{part}`: {len(mine)} cells, {3 * hours:.1f} at 3 runs per cell, {5 * hours:.1f} if every cell needed 5")
    for lvl in (1, 2):
        print(f"wall hours at {lvl} cell(s) at a time: {tot3 / lvl:.1f} at 3 runs per cell, {tot5 / lvl:.1f} if every cell needed 5")
    mx = max((r[4] for r in rows if r[4]), default=0)
    print(f"largest memory need of a cell: {mx} MiB; cells without a learned peak (calibrated first at the cap): {len(nopeak)}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
