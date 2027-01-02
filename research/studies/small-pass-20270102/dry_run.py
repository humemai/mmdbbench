"""The dry run of the kit (humemai/mmdbbench#794): every cell of the pass with its estimated hours and memory, and the totals. Nothing starts.

    uv run --no-project python -I dry_run.py HARNESS_EXPERIMENTS OUT.tsv LANE=WORK_FOLDER[,LANE=WORK_FOLDER...] [--old LANE=rows.jsonl ...] [--vector schedule.json]

Reads what the lanes' own `plan` wrote (WORK/schedule.json: the cells, the runs each needs, the cap) and peaks.json (learned or reused peaks), never the stores. Per cell:
  part     `one` (no client count) or `clients` (the cell names 1, 2, or 4 clients): the two parts of the queue, run one after the other
  memory   ceil(1.2 x learned peak) in MiB, never above the cap, when the cell has a peak; else the cap (it is calibrated first). Every client count of one test
           takes the largest figure among them, as the queue books it
  wall     part `clients`: 70 s, the registered 10 s warm-up and 60 s window (basis `floor`: start, store copy, cache drop, and a served database's load are not in it;
           a write test can end before its window). Part `one`: the median `wall_s` of the valid rows of the same cell in the stopped run's rows (--old), basis
           `cell`; else the median of its lane, basis `lane`; else of every lane, basis `all`; without --old it is unknown
  hours    three valid runs times the wall time of one run
Key-value tests all have a client count.
The hours are run-hours; four tests at once divide them by four at best, less where the memory budget or the last few tests leave a worker idle. They are a
rough estimate before calibration: `mixed-balance` gives the hours from measured walls.
"""

import json
import math
import os
import statistics
import sys


CLIENT_FLOOR_S = 70.0  # docs/decisions.md 2026-12-31: at least 10 s of warm-up and 60 s of measurement

VECTOR_CAP_MIB = 24 * 1024  # the vector lane's `--mem-gib`, which the kit leaves at its default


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
    import shared_queue as sq
    import table_core as core

    walls = {}
    for lane, path in olds.items():
        for line in open(path):
            r = json.loads(line)
            if r.get("valid") and r.get("wall_s"):
                if core.is_client_cell(core.cell_id(r)):
                    continue
                w = r["wall_s"]
                walls.setdefault(lane, {}).setdefault(core.cell_id(r), []).append(w)
    med = {lane: {c: statistics.median(v) for c, v in d.items()} for lane, d in walls.items()}
    lane_med = {lane: statistics.median(d.values()) for lane, d in med.items() if d}
    all_med = statistics.median(lane_med.values()) if lane_med else None
    rows, nopeak = [], set()

    def wall_of(lane, cell):
        if core.is_client_cell(cell):
            return CLIENT_FLOOR_S, "floor"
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
        need = {}
        for c in sch["needed"]:
            orig = c.removesuffix("~aa")
            need[c] = min(cap[c], math.ceil(1.2 * peaks[orig])) if orig in peaks else cap[c]
        need = sq.share_max(need)  # as the queue books it: every client count of one test at the largest among them
        for c, n in sorted(sch["needed"].items()):
            orig = c.removesuffix("~aa")
            mem = need[c]
            if orig not in peaks:
                nopeak.add((lane, c))
            w, basis = wall_of(lane, orig)
            rows.append((lane, c, c.split("/", 1)[0], n, mem, w, basis))
    if vector:
        vs = json.load(open(vector))
        pk = os.path.join(os.path.dirname(vector), "run", "peaks.json")
        peaks = json.load(open(pk)) if os.path.exists(pk) else {}
        cells = sorted(vs["cells"] + [vs["control"]["copy"]])
        need = {}
        for c in cells:
            orig = c.removesuffix("@aa")
            need[c] = min(VECTOR_CAP_MIB, math.ceil(1.2 * peaks[orig])) if orig in peaks else VECTOR_CAP_MIB
        need = sq.share_max(need)
        for c in cells:
            orig = c.removesuffix("@aa")
            mem = need[c]
            if orig not in peaks:
                nopeak.add(("vector", c))
            w, basis = wall_of("vector", c)
            rows.append(("vector", c, c.split("/", 1)[0], vs["needed"], mem, w, basis if basis != "cell" else "lane"))
    with open(out, "w") as fh:
        fh.write("lane\tcell\tengine\truns\tmemory_mib\twall_s\tbasis\thours_at_runs\tpart\n")
        for lane, c, b, n, mem, w, basis in rows:
            h = (n * w / 3600) if w else ""
            part = "clients" if core.is_client_cell(c) else "one"
            fh.write(f"{lane}\t{c}\t{b}\t{n}\t{'' if mem is None else mem}\t{'' if w is None else round(w, 1)}\t{basis}\t{'' if h == '' else round(h, 3)}\t{part}\n")
    print(f"cells {len(rows)}; wall unknown for {sum(1 for r in rows if r[5] is None)}; basis counts {dict((k, sum(1 for r in rows if r[6] == k)) for k in ('cell', 'lane', 'all', 'floor'))}")
    total = 0.0
    for part in ("one", "clients"):
        here = [r for r in rows if core.is_client_cell(r[1]) == (part == "clients")]
        per = {}
        for lane, c, b, n, mem, w, basis in here:
            per[lane] = per.get(lane, 0) + (n * w / 3600 if w else 0)
        hours = sum(per.values())
        total += hours
        print(f"part `{part}`: {len(here)} cells, {hours:.1f} run-hours at the scheduled counts, {hours / 4:.1f} at 4 tests at a time")
        print("  run-hours per lane: " + ", ".join(f"{k} {v:.1f}" for k, v in sorted(per.items())))
    print(f"both parts: {total:.1f} run-hours, {total / 4:.1f} at 4 tests at a time")
    mx = max((r[4] for r in rows if r[4]), default=0)
    print(f"largest memory need of a cell: {mx} MiB; cells without a learned peak (calibrated first at the cap): {len(nopeak)}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
