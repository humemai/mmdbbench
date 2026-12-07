#!/usr/bin/env python3
"""hours.py: the hours of every experiment and the SCHEDULE, by arithmetic on logged durations. Nothing is measured here and nothing is started.

  hours.py report --kit ../mini-ab-lanes-20261114 --ranges e2/ranges.json [--base '2026-11-14 17:15']   print hours.md and schedule.md content
  hours.py --selftest

INPUTS (every one labelled): the kit's estimate_lanes.py (the laptop gate2 logged seconds per process; mini slowdown x1.5 and 10 s gate wait ASSUMED by the kit,
laptop x1.0 and 0 s), e2/ranges.json (logged phase seconds of the n=3 rows of each cell class), e2_plan.py (ladder, arms, assumed lane and hog warm-up), e4_faults.py (the deadlines
of the cases). ASSUMED here and printed as such: preparation per experiment, case set-up factor, record writing, the Stateloop coordination wait, and the mini's busy time
(the post3 rerun ends about 17:15 KST, then the CrateDB OLTP rerun takes 4 to 7 hours: the owner's brief).
"""
import importlib.util
import os
import re
import subprocess
import sys
import time

PREP_H = {"E1": 0.75, "E2": 1.0, "E2L": 0.5, "E3": 0.75, "E4_mini": 0.25, "E4_laptop": 0.25, "E5": 0.5}      # ASSUMED: deploy, preflight, dry run of the plan, write-up
CASE_FACTOR = 3.0                    # ASSUMED: set-up, the action and the tear-down of an E4 case take 3 x its deadline
STATEFLOW_WAIT_H = 0.5               # ASSUMED: the coordination with the Stateloop session before the laptop compare2 lane
MINI_BUSY_H = (4.0, 7.0)             # the owner's brief: the CrateDB OLTP rerun after the post3 rerun
LOCK_PASSES, LOCK_CONDS = 2, 5     # e2_plan.py LOCK_CONDITIONS, 2 passes
BASE_FMT = "%Y-%m-%d %H:%M"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def parse_pilot_rows(text):
    """The first table of the kit's estimate output: | key | what | planned h | cap h |  ->  {key: (planned, cap)}"""
    rows, on = {}, False
    for line in text.splitlines():
        if line.startswith("### The pilot"):
            on = True
            continue
        if on and line.startswith("###"):
            break
        m = re.match(r"^\| (\w+) \| [^|]+ \| ([0-9.]+) \| ([0-9.]+) \|$", line)
        if on and m:
            rows[m.group(1)] = (float(m.group(2)), float(m.group(3)))
    return rows


def kit_estimate(kit_dir, slow, wait):
    out = subprocess.run([sys.executable, "-I", os.path.join(kit_dir, "estimate_lanes.py"), "estimate", "--slow", str(slow), "--wait", str(wait)], capture_output=True, text=True, check=True).stdout
    rows = parse_pilot_rows(out)
    for k in ("3", "2", "1", "solo"):
        if k not in rows:
            raise SystemExit(f"the kit's estimate output has no row {k}: its format changed, fix parse_pilot_rows")
    return rows


def parse_schedule_rows(text):
    """The kit's schedule table of the nine candidate studies: {n lanes: (planned h, cap h)} and the one-laptop-lane queue."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"^\| (\d) mini lane\(s\), longest first, plus \d+ min start offset \| ([0-9.]+) \| ([0-9.]+) \|$", line)
        if m:
            out[m.group(1)] = (float(m.group(2)), float(m.group(3)))
        m = re.match(r"^\| one laptop lane, studies in a queue \| ([0-9.]+) \| ([0-9.]+) \|$", line)
        if m:
            out["laptop1"] = (float(m.group(1)), float(m.group(2)))
    return out


def kit_schedule(kit_dir, slow, wait):
    out = subprocess.run([sys.executable, "-I", os.path.join(kit_dir, "estimate_lanes.py"), "estimate", "--slow", str(slow), "--wait", str(wait)], capture_output=True, text=True, check=True).stdout
    rows = parse_schedule_rows(out)
    if not {"1", "2", "3"} <= set(rows):
        raise SystemExit("the kit's estimate output has no schedule rows: its format changed, fix parse_schedule_rows")
    return rows


def experiments(kit_rows_mini, kit_rows_laptop, lock_run_h, e2h, e4_mini_h, e4_laptop_h, e1_fallback=None):
    """Return the experiment table: id, host, minimum h (the planned ladder step or planned rounds), cap h, what is in it. All numbers come from the inputs."""
    solo_p, solo_c = kit_rows_mini["solo"]
    n3_p, n3_c = kit_rows_mini["3"]
    lsolo_p, lsolo_c = kit_rows_laptop["solo"]
    l2_p, l2_c = kit_rows_laptop["2"]
    t_p = lock_run_h * LOCK_PASSES * LOCK_CONDS
    ex = [
        {"id": "E4a", "host": "mini", "min": e4_mini_h + PREP_H["E4_mini"], "cap": e4_mini_h + PREP_H["E4_mini"], "what": "guard and kill-switch fault injection with fake jobs (cases M1 to M7, B1, B2 model)"},
        {"id": "E1", "host": "mini", "min": PREP_H["E1"] + 2 * solo_p + n3_p, "cap": PREP_H["E1"] + 2 * solo_c + n3_c, "what": "kit pilot: solo, 3 lanes in parallel, solo again (the bracket added as gap G3); fallback N=2 not included"},
        {"id": "E2L", "host": "mini", "min": PREP_H["E2L"] + t_p, "cap": PREP_H["E2L"] + t_p * 1.4, "what": "resource lock: a compare lane beside no hog, hog-1, hog-6, hog-6 + 2 lanes, io hog; 2 passes (cap = one declared REPEAT of one condition, 40 percent)"},
        {"id": "E2", "host": "mini", "min": PREP_H["E2"] + e2h["total"][3], "cap": PREP_H["E2"] + e2h["total"][10], "what": "cell classes solo versus beside: 7 arms x 3 classes, ladder of 3, 5, 10 blocks (min = 3 blocks, cap = 10)"},
        {"id": "E5m", "host": "mini", "min": PREP_H["E5"], "cap": PREP_H["E5"], "what": "qualification record of the mini"},
        {"id": "E4b", "host": "laptop", "min": e4_laptop_h + PREP_H["E4_laptop"], "cap": e4_laptop_h + PREP_H["E4_laptop"], "what": "queue and kit fault injection with fake jobs (cases L1 to L6)"},
        {"id": "E3", "host": "laptop", "min": PREP_H["E3"] + STATEFLOW_WAIT_H + 2 * lsolo_p + l2_p, "cap": PREP_H["E3"] + STATEFLOW_WAIT_H + 2 * lsolo_c + l2_c, "what": "kit pilot on the laptop: solo (cores 6,7), 2 lanes (6,7 and 10,11), solo again"},
        {"id": "E5l", "host": "laptop", "min": PREP_H["E5"], "cap": PREP_H["E5"], "what": "qualification record of the laptop"},
    ]
    return ex


DEPS = {"E4a": [], "E1": ["E4a"], "E2L": ["E1"], "E2": ["E1", "E2L"], "E5m": ["E4a", "E1", "E2L", "E2"], "E4b": [], "E3": ["E4b"], "E5l": ["E4b", "E3"]}
ORDER = {"mini": ["E4a", "E1", "E2L", "E2", "E5m"], "laptop": ["E4b", "E3", "E5l"]}


def schedule(ex, base_epoch):
    byid = {e["id"]: e for e in ex}
    out = []
    for host, ids in ORDER.items():
        busy = MINI_BUSY_H if host == "mini" else (0.0, 0.0)        # only the mini is busy with the campaign; the laptop is free from the base time
        lo, hi = base_epoch + busy[0] * 3600, base_epoch + busy[1] * 3600
        for i in ids:
            e = byid[i]
            out.append({"id": i, "host": host, "after": DEPS[i], "start_min": lo, "end_min": lo + e["min"] * 3600, "start_cap": hi, "end_cap": hi + e["cap"] * 3600})
            lo, hi = lo + e["min"] * 3600, hi + e["cap"] * 3600
    return out


def fmt(t):
    return time.strftime("%m-%d %H:%M", time.localtime(t))


def md(ex, sched):
    lines = ["| id | host | what | minimum h | cap h |", "|---|---|---|---|---|"]
    for e in ex:
        lines.append(f"| {e['id']} | {e['host']} | {e['what']} | {e['min']:.1f} | {e['cap']:.1f} |")
    for h in ("mini", "laptop"):
        lines.append(f"| total {h} | {h} | | {sum(e['min'] for e in ex if e['host'] == h):.1f} | {sum(e['cap'] for e in ex if e['host'] == h):.1f} |")
    lines += ["", "| id | host | after | start earliest (minimum, CrateDB 4 h) | end (minimum) | start latest (cap, CrateDB 7 h) | end (cap) |", "|---|---|---|---|---|---|---|"]
    for s in sched:
        lines.append(f"| {s['id']} | {s['host']} | {', '.join(s['after']) or '-'} | {fmt(s['start_min'])} | {fmt(s['end_min'])} | {fmt(s['start_cap'])} | {fmt(s['end_cap'])} |")
    return "\n".join(lines)


def selftest():
    sample = "### The pilot (x)\n\n| run | what | planned (13 rounds) h | at the cap (21 rounds) h |\n|---|---|---|---|\n| 3 | 3 lanes in parallel | 1.12 | 1.74 |\n| 2 | two | 1.62 | 2.53 |\n| 1 | one | 2.31 | 3.66 |\n| solo | solo control (alone on the machine) | 0.94 | 1.44 |\n| laptop | the same | 0.59 | 0.96 |\n\n### Nine\n| 9 | x | 1.0 | 2.0 |\n"
    r = parse_pilot_rows(sample)
    assert r == {"3": (1.12, 1.74), "2": (1.62, 2.53), "1": (2.31, 3.66), "solo": (0.94, 1.44), "laptop": (0.59, 0.96)}, r
    mini = {"3": (1.0, 2.0), "2": (1.5, 3.0), "1": (2.0, 4.0), "solo": (1.0, 2.0)}
    lap = {"3": (0.5, 1.0), "2": (0.6, 1.2), "1": (1.0, 2.0), "solo": (0.4, 0.8)}
    e2h = {"total": {3: 10.0, 5: 17.0, 10: 35.0}}
    ex = experiments(mini, lap, 0.5, e2h, 1.0, 0.5)
    by = {e["id"]: e for e in ex}
    assert abs(by["E1"]["min"] - (0.75 + 2 * 1.0 + 1.0)) < 1e-9 and abs(by["E1"]["cap"] - (0.75 + 2 * 2.0 + 2.0)) < 1e-9
    assert abs(by["E2"]["min"] - 11.0) < 1e-9 and abs(by["E2"]["cap"] - 36.0) < 1e-9
    assert abs(by["E2L"]["min"] - (0.5 + 0.5 * 10)) < 1e-9 and by["E2L"]["cap"] > by["E2L"]["min"]
    assert abs(by["E3"]["min"] - (0.75 + 0.5 + 0.8 + 0.6)) < 1e-9
    assert all(e["cap"] >= e["min"] for e in ex) and sorted(DEPS) == sorted(by)
    base = time.mktime(time.strptime("2026-11-14 17:15", BASE_FMT))
    sc = schedule(ex, base)
    s = {x["id"]: x for x in sc}
    assert abs(s["E4a"]["start_min"] - (base + 4 * 3600)) < 1 and abs(s["E4a"]["start_cap"] - (base + 7 * 3600)) < 1
    assert abs(s["E1"]["start_min"] - s["E4a"]["end_min"]) < 1 and abs(s["E2"]["start_cap"] - s["E2L"]["end_cap"]) < 1
    assert s["E4b"]["start_min"] == base and s["E3"]["start_min"] == s["E4b"]["end_min"]
    for e in sc:
        for d in e["after"]:
            dep = next(x for x in sc if x["id"] == d)
            assert dep["host"] == e["host"] and e["start_min"] >= dep["end_min"] - 1 and e["start_cap"] >= dep["end_cap"] - 1, (e["id"], d)
    assert "total mini" in md(ex, sc)
    assert parse_schedule_rows("| 1 mini lane(s), longest first, plus 8 min start offset | 7.31 | 11.73 |\n| 3 mini lane(s), longest first, plus 8 min start offset | 2.74 | 4.34 |\n| one laptop lane, studies in a queue | 1.86 | 3.01 |\n") == {"1": (7.31, 11.73), "3": (2.74, 4.34), "laptop1": (1.86, 3.01)}
    print("hours selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    if argv[:1] == ["report"]:
        def opt(name, default=None):
            return argv[argv.index(name) + 1] if name in argv else default
        here = os.path.dirname(os.path.abspath(__file__))
        kit = opt("--kit")
        import json
        ranges = json.load(open(opt("--ranges")))
        plan = load(os.path.join(here, "e2_plan.py"), "e2_plan")
        faults = load(os.path.join(here, "e4_faults.py"), "e4_faults")
        est = load(os.path.join(kit, "estimate_lanes.py"), "estimate_lanes")
        mini = kit_estimate(kit, 1.5, 10)
        lap = kit_estimate(kit, 1.0, 0)
        P, gap, _span, _nround, _nruns = est.logged()
        run_s = est.study_hours([(P[u], 3) for u in est.SOLO], plan.LOCK_ROUNDS + 1, 1.5, gap, 10)
        lock_run_h = (run_s + plan.LANE_WARM_S) / 3600.0
        e4m = sum(c["deadline_s"] for c in faults.CASES if c["host"] in ("mini", "both") and c["mech"] != "model") * CASE_FACTOR / 3600.0
        e4l = sum(c["deadline_s"] for c in faults.CASES if c["host"] == "laptop") * CASE_FACTOR / 3600.0
        ex = experiments(mini, lap, lock_run_h, plan.hours(ranges), e4m, e4l)
        base = time.mktime(time.strptime(opt("--base", "2026-11-14 17:15"), BASE_FMT))
        sched = schedule(ex, base)
        print(md(ex, sched))
        if opt("--json"):
            json.dump({"experiments": ex, "schedule": sched, "kit_mini": mini, "kit_laptop": lap, "e2l_run_h": lock_run_h, "nine_studies_mini_speed": kit_schedule(kit, 1.5, 10),
                       "nine_studies_laptop_speed": kit_schedule(kit, 1.0, 0)}, open(opt("--json"), "w"), indent=1)
        print(f"\nINPUT kit estimate mini (slow 1.5, wait 10): {mini}\nINPUT kit estimate laptop (slow 1.0, wait 0): {lap}\nE2L one run ({plan.LOCK_ROUNDS + 1} rounds of the solo set + {plan.LANE_WARM_S:.0f} s warm-up): {lock_run_h:.2f} h\nE4 mini fault cases (non-model): {e4m:.2f} h, laptop: {e4l:.2f} h (case factor {CASE_FACTOR}, ASSUMED)")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
