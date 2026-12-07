#!/usr/bin/env python3
"""REMOVE WHEN: the native-memory fix of #333 and #335 is merged (README.md in this folder).
table.py RESULTDIR [RESULTDIR ...]: one table of the cells (*.jsonl of run.sh) per (arm, shape): the clean repetitions (rep >= 1) as median and
range, the unit of every column in its name. Rep 0 (the GC-log cell) is shown apart. Run with `uv run --no-project python -I table.py DIR`."""
import glob
import json
import os
import statistics
import sys


def load(path):
    out = {"calls": [], "window": None, "traced": None, "info": {}}
    for line in open(path):
        line = line.strip()
        if not line.startswith("{"):
            continue
        d = json.loads(line)
        k = d.get("kind")
        if k == "call":
            out["calls"].append(d)
        elif k == "window":
            out["window"] = d
        elif k == "traced":
            out["traced"] = d
        elif k == "info":
            out["info"].update(d)
        elif k == "end":
            out["end"] = d
    return out


def med(xs):
    return statistics.median(xs) if xs else float("nan")


def fmt(xs, nd=1):
    if not xs:
        return "-"
    return f"{med(xs):.{nd}f} [{min(xs):.{nd}f}-{max(xs):.{nd}f}]"


def main():
    cells = {}
    for d in sys.argv[1:]:
        for p in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
            label = os.path.basename(p)[: -len(".jsonl")]
            arm, shape, rep = label.split("-")[0], "-".join(label.split("-")[1:-1]), int(label.split("-")[-1][1:])
            r = load(p)
            if not r["window"] or not r.get("end", {}).get("ok"):
                print(f"# {label}: no result ({r.get('end')})")
                continue
            cells.setdefault((shape, arm), []).append((rep, r))
    print(f"{'shape':9} {'arm':4} {'n':>2} | {'wall s/window':>20} | {'peak RSS MiB':>22} | {'anon end MiB':>22} | {'anon growth MiB':>22} | {'cg anon growth':>20} | pack: n/rows/MiB | send: n/rows")
    for (shape, arm), lst in sorted(cells.items()):
        clean = [r for rep, r in lst if rep >= 1]
        w = [r["window"] for r in clean]
        c0 = clean[0]["calls"][0] if clean else None
        print(f"{shape:9} {arm:4} {len(clean):>2} | {fmt([x['wall_s'] for x in w], 2):>20} | {fmt([x['hwm_mib'] for x in w], 0):>22} | {fmt([x['anon_end_mib'] for x in w], 0):>22} | "
              f"{fmt([x['anon_growth_mib'] for x in w], 0):>22} | {fmt([x['cg_anon_growth_mib'] for x in w if 'cg_anon_growth_mib' in x], 0):>20} | "
              + (f"{c0['n_pack']}/{c0['pack_max_rows']}/{c0['pack_packed_mib_max']:.1f} | {c0['n_send']}/{c0['send_max_rows']}" if c0 else "-"))
    print("\n# the traced call (tracemalloc + 2 ms RssAnon sampler; NOT a timing), first clean cell of each arm")
    for (shape, arm), lst in sorted(cells.items()):
        for rep, r in lst:
            t = r["traced"]
            if rep >= 1 and t:
                packs = [e for e in t["events"] if e["ev"] == "pack"]
                sends = [e for e in t["events"] if e["ev"] == "send"]
                print(f"{shape:9} {arm:4} anon start {t['anon_start']:.0f} peak {t['anon_peak_sampled']:.0f} (at {t['anon_peak_at_s']:.2f} s of {t['wall_s']:.2f}) end {t['anon_end']:.0f} | "
                      f"tracemalloc peak whole call {t['tm_peak_whole_call_mib']:.1f} MiB | pack x{len(packs)} max tm peak "
                      f"{max([e.get('tm_peak_mib', 0) for e in packs] or [0]):.1f} MiB, max rows {max([e['rows'] or 0 for e in packs] or [0])} | send x{len(sends)} max rows {max([e['rows'] for e in sends] or [0])}")
                break


if __name__ == "__main__":
    main()
