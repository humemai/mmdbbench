"""Reuse the finished memory calibration of the stopped run (humemai/mmdbbench#794, README rule 6).

    uv run --no-project python -I calib_reuse.py LANE WORK_FOLDER OLD_PEAKS.json ENGINE[,ENGINE...]

Copies the peak of a cell from OLD_PEAKS.json into WORK_FOLDER/peaks.json when (1) the cell's engine is in the list, which names the engines whose pins did not move between the stopped
run's harness and this kit (config.env CALIB_REUSE_ENGINES), and (2) the lane's own `plan` has written WORK_FOLDER/schedule.json and the cell is one of its calibrated cells. A peak already in
peaks.json is kept. Nothing else is touched: every other cell is calibrated by the pass. Prints what it copied, per engine, and what it left (and why), so a reader can check the count.
"""

import json
import os
import sys


def main(argv):
    lane, work, old_path, engines = argv[0], argv[1], argv[2], set(argv[3].split(","))
    old = json.load(open(old_path))
    sched = json.load(open(os.path.join(work, "schedule.json")))
    want = {c for c, src in sched["peak_source"].items() if src == "cap" and c in sched["needed"] and not c.endswith("~aa")}
    path = os.path.join(work, "peaks.json")
    peaks = json.load(open(path)) if os.path.exists(path) else {}
    took, kept, no_old, other = {}, 0, 0, {}
    for c in sorted(want):
        b = c.split("/", 1)[0]
        if b not in engines:
            other[b] = other.get(b, 0) + 1
        elif c in peaks:
            kept += 1
        elif c in old:
            peaks[c] = old[c]
            took[b] = took.get(b, 0) + 1
        else:
            no_old += 1
    tmp = path + ".new"
    json.dump(peaks, open(tmp, "w"), indent=1, sort_keys=True)
    os.replace(tmp, path)
    print(f"calibration reuse {lane}: copied {sum(took.values())} peaks {took}; already there {kept}; engine in the list but no old peak for the cell {no_old}")
    print(f"calibration reuse {lane}: calibrated by this pass (engine pin moved or engine new): {sum(other.values())} cells {other}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
