"""The two-slot driver (PREREG-vector-lane.md section 5): two cells start together, the one that ends first runs again until the other ends.

`argv_for(side)` returns the command of a side's cell. The repeats are never data: their rows carry role=repeat and the driver stops the last
one when the other cell ends. Every launch is logged with its start and end so that the validity rules can read the neighbour's coverage.
"""
import json
import os
import subprocess
import threading
import time

from . import covariates

SLOT_CPUS = {"A": "0-5", "B": "6-11"}


def cpu_list(spec):
    from .cell import parse_cpus
    return sorted(parse_cpus(spec))


def run_pair(entry, argv_for, slots=None, log_path=None, gate=covariates.temperature_gate, taskset=True, poll_s=0.5,
             read_stat=lambda: covariates._read("/proc/stat")):
    """Run one pair of the schedule. Returns the list of launch records (also appended to log_path)."""
    slots = slots or SLOT_CPUS
    passed, temp = gate()
    sides = {"a": entry["a"], "b": entry["b"]}
    done = {k: threading.Event() for k in sides}
    records = []
    lock = threading.Lock()
    t_pair0 = time.time()
    stat0 = covariates.parse_cpu_busy(read_stat() or "")

    def launch(side, role):
        spec = sides[side]
        env = dict(os.environ, VECLANE_SLOT=spec["slot"], VECLANE_PAIR=entry["pair"], VECLANE_ROLE=role,
                   VECLANE_CPUS=slots[spec["slot"]],
                   VECLANE_NEIGHBOUR=sides["b" if side == "a" else "a"]["cell"])
        argv = argv_for(side, role)
        if taskset:
            argv = ["taskset", "-c", slots[spec["slot"]]] + argv
        start = time.time()
        proc = subprocess.Popen(argv, env=env)
        other = "b" if side == "a" else "a"
        while True:
            try:
                rc = proc.wait(timeout=poll_s)
                break
            except subprocess.TimeoutExpired:
                if role == "repeat" and done[other].is_set():
                    proc.terminate()
                    rc = proc.wait()
                    break
        rec = {"pair": entry["pair"], "round": entry["round"], "side": side, "cell": spec["cell"], "slot": spec["slot"],
               "role": role, "start": start, "end": time.time(), "rc": rc}
        with lock:
            records.append(rec)

    def side_thread(side):
        launch(side, "data" if sides[side]["data"] else "standin")
        done[side].set()
        other = "b" if side == "a" else "a"
        while not done[other].is_set():
            launch(side, "repeat")

    threads = [threading.Thread(target=side_thread, args=(s,)) for s in sides]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    stat1 = covariates.parse_cpu_busy(read_stat() or "")
    used = set()
    for s in sides.values():
        used |= set(cpu_list(slots[s["slot"]]))
    foreign = covariates.busy_cores(stat0, stat1, [c for c in stat1 if c not in used])
    starts = [r["start"] for r in records if r["role"] in ("data", "standin")]
    skew = max(starts) - min(starts) if starts else 0.0
    for r in records:
        r.update({"start_skew_s": skew, "foreign_busy_cores": foreign, "gate_passed": passed, "gate_temp_c": temp,
                  "pair_started": t_pair0})
    if log_path:
        with open(log_path, "a", encoding="utf-8") as f:
            for r in sorted(records, key=lambda r: r["start"]):
                f.write(json.dumps(r) + "\n")
    return records
