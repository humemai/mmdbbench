"""Every load of a run, measured the way tests are (humemai/mmdbbench#1352): on the booked host, through `shared_queue`, two cores each and up to four at once, memory booked so that
the sum fits the budget, until every store has 3 counted loads. The figure that is published is their median (`table_core.load_records`).

usage: load_queue.py --units FILE --budget-gb G --margin-mb M --cap-gb C --out DIR [--peaks FILE] -- COMMAND...
       load_queue.py peaks WORK_ROOT        prints the load peaks of a work folder in the form `--peaks` reads

FILE of `--units` has one line per store: `lane<TAB>name<TAB>work folder`, the names of the data labels (the text lane: `<engine>.<config>.<dataset>[.vec]`). COMMAND loads one of them:
it gets LOAD_LANE and LOAD_NAME, and the memory it booked in MMDB_STEP_SCOPE_MB.

Booking: 1.2 times the load's own peak once one load of it ran (or the figure `--peaks` gives it), else the full limit. A load that ends below the full limit for anything but time
runs again at the full limit and does not count. At the full limit the first `over cap` or `out of memory` ends the loads of that store, and its store is gone, so the tests show
that outcome. The store of the last load stays: the tests copy it. A run that is stopped goes on where it was.
"""

import argparse
import glob
import json
import math
import os
import shutil
import signal
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _d in (HERE, os.path.join(HERE, "table_lanes")):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import memory_peak  # noqa: E402
import shared_queue as sq  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
import worker_sets  # noqa: E402
from vector_lane import covariates  # noqa: E402

LOADS = 3


def rel_of(lane, name):
    """The folder of a load below `work/store`."""
    if lane != "text":
        return name
    backend, config, dataset, *vec = name.split(".")
    return os.path.join(dataset, ".".join([backend, config, *vec]))


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):  # ValueError: a stop or a kill cut the write of a `load.json`
        return default


def peak_of(rec):
    """The largest memory peak in MiB a load record states, or None."""
    seen = [rec.get(k) for k in ("load_mem_peak_mib", "load_server_mem_peak_mib")]
    return max((x for x in seen if x), default=None)


def booked(peak, full):
    return full if not peak else min(full, math.ceil(driver.PEAK_FACTOR * peak))


def drop_store(store):
    """Remove an earlier load of this store, its Docker volumes included, so that every load starts from nothing."""
    volumes = memory_peak.store_volumes(store, read_json(os.path.join(store, "load.json")))
    if volumes:
        subprocess.run(["docker", "volume", "rm", "-f", *volumes], capture_output=True)
    shutil.rmtree(store, ignore_errors=True)


def scale_for(lane, name):
    """The scale an over-limit record names, as `load_supervised` would; None where the store's name already says which cells it holds."""
    parts = name.split(".")
    if lane == "table" and len(parts) > 1:
        return parts[1]
    if lane == "text":
        sys.path.insert(0, os.path.join(HERE, "text_search_lane"))
        import text_search_data

        return text_search_data.DATASETS[parts[2]]["scale"]
    return None


class Proc:
    """A load in its own process group: a stop reaches everything it started."""

    def __init__(self, argv, env, log):
        with open(log, "a", encoding="utf-8") as out:
            self.p = subprocess.Popen(argv, env=env, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)

    def poll(self):
        return self.p.poll()

    def kill(self):
        try:
            os.killpg(self.p.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


def run(units, command, cfg, full, out, seeds=None, log=print, cpu_stat=None, **queue_kw):
    """Load every unit {(lane, name): work folder} until it has `LOADS` counted loads or ended. Returns {"lane|name": how it ended}, None for one with all its loads."""
    seeds = seeds or {}
    os.makedirs(out, exist_ok=True)
    of = {f"{lane}|{name}": (lane, name, work) for (lane, name), work in units.items()}
    commit = os.environ.get("MMDB_HARNESS_COMMIT")

    def paths(cell):
        lane, name, work = of[cell]
        rel = rel_of(lane, name)
        return os.path.join(work, "store", rel), core.load_samples_path(work, rel), core.load_over_cap_path(work, name)

    state = {}
    for cell in of:
        got = read_json(paths(cell)[1])
        state[cell] = got if got and got.get("harness") == commit else {"harness": commit, "loads": [], "ended": None}
    peaks = {}
    for cell in of:
        own = max((p for p in map(peak_of, state[cell]["loads"]) if p), default=None)
        # a load that failed below the full limit keeps the full one, also after a restart
        peaks[cell] = full if state[cell].get("raised") else booked(own or seeds.get(cell), full)
    outside, before = [], {}
    if cpu_stat:  # foreign load: busy cores outside the cpus of the pass, as for a timed run
        outside = [c for c in covariates.parse_cpu_busy(cpu_stat()) if c not in sq.parse_cpus(cfg.placement)]
    order = sorted(of, key=lambda c: (-peaks[c], c))  # the largest first: they start while the budget is empty
    queue = {
        "needed": dict.fromkeys(of, LOADS),
        "jobs": [
            {"job": f"l{rep}-{i:04d}", "cell": c, "rep": rep, "block": 1}
            for rep in range(1, LOADS + 1)
            for i, c in enumerate(order)
        ],
        "n_workers": cfg.n,
        "seed": 0,
        "full_mb": dict.fromkeys(of, full),
    }

    def start(job, cpus, need):
        lane, name, work = of[job["cell"]]
        store, _, over = paths(job["cell"])
        drop_store(store)
        step = os.path.join(
            of[job["cell"]][2], f"queued_step_{name}.json"
        )  # in the work folder: a container writes only there
        for stale in (over, step):
            if os.path.exists(stale):
                os.remove(stale)
        if cpu_stat:
            before[job["cell"]] = covariates.parse_cpu_busy(cpu_stat())
        env = dict(
            os.environ,
            LOAD_LANE=lane,
            LOAD_NAME=name,
            HUMEM_HOST_CPUS=cpus,
            MMDB_STEP_RECORD_COPY=step,
            **{core.STEP_SCOPE_ENV: str(sq.cell_limit_mb(need, full)), "MMDB_CELL_CORES": str(cfg.share)},
        )
        return Proc(["taskset", "-c", cpus, *command], env, os.path.join(out, f"{lane}.{name}.log"))

    def save(cell):
        path = paths(cell)[1]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        core.write_json_atomic(path, state[cell])

    def end(cell, outcome, rec):
        store, _, over = paths(cell)
        drop_store(store)
        if outcome != "nothing to load" and not os.path.exists(over):  # killed with its scope: the tests still need it
            name = of[cell][1]
            core.write_json_atomic(
                over,
                {
                    "name": name,
                    "outcome": outcome,
                    "cap_s": core.load_cap_s("small"),
                    "scale": scale_for(of[cell][0], name),
                    "error": "the load with its index build ran out of memory",
                    "ts_utc": core.now_utc(),
                },
            )
        state[cell]["ended"] = outcome
        save(cell)
        rec["settled"] = outcome

    def finish(job, proc, rec):
        cell = job["cell"]
        store, _, over = paths(cell)
        code = proc.poll()
        record, info = read_json(over), read_json(os.path.join(store, "load.json"))
        outcome = record.get("outcome", "over cap") if record else None
        _, name, work = of[cell]
        if code and (read_json(os.path.join(work, f"queued_step_{name}.json")) or {}).get("outcome") == "out of memory":
            outcome = outcome or "out of memory"
        if code in (-signal.SIGKILL, 128 + signal.SIGKILL):
            outcome = outcome or "out of memory"
        void = rec.get("throttle_reason")
        if cpu_stat:
            busy = covariates.busy_cores(before[cell], covariates.parse_cpu_busy(cpu_stat()), outside)
            if busy > sq.FOREIGN_MAX_CORES:
                void = f"{sq.FOREIGN_PREFIX} CPU {busy:.2f} cores"
        if void:  # an outside cause: the load is repeated, whatever it left
            drop_store(store)
            if record:
                os.remove(over)
            return void
        if (outcome or code) and outcome != "over cap" and rec["need_mb"] < full:
            if record:
                os.remove(over)
            state[cell]["raised"] = True
            save(cell)
            return f"{sq.MEMORY_END_PREFIX}: {outcome or f'exit {code}'} below the full limit"
        if outcome:
            end(cell, outcome, rec)
            return None
        if code:
            return f"load failed with exit {code}"
        if info is None:  # the lane skips it: no vector index, or a database that cannot start here
            end(cell, "nothing to load", rec)
            return None
        state[cell]["loads"].append(
            {
                k: info.get(k)
                for k in (*core.LOAD_FIGURES, "load_stages", "load_mem_peak_mib", "load_server_mem_peak_mib")
            }
        )
        save(cell)
        if not state[cell].get("raised") and peak_of(info):
            peaks[cell] = booked(peak_of(info), full)
        rec["figure"] = info.get("build_s")
        return None

    res = sq.run_queue(
        cfg,
        queue,
        peaks,
        start,
        finish,
        have={c: len(s["loads"]) for c, s in state.items()},
        settled={c: s["ended"] for c, s in state.items() if s["ended"]},
        log=log,
        **queue_kw,
    )
    ends = {}
    for c in of:
        ends[c] = state[c]["ended"] or (None if len(state[c]["loads"]) >= LOADS else "failed")
        if ends[c] == "failed":
            log(f"loads: {c} has {len(state[c]['loads'])} of {LOADS} loads: {res['broken'].get(c, 'not finished')}")
    return ends


def read_stat():
    with open("/proc/stat", encoding="ascii") as f:
        return f.read()


def peaks_of_root(root):
    """{"lane|name": MiB} of every `load.json` below `root/<lane>/work/store`, for `--peaks`: it only sizes a booking."""
    out = {}
    for path in sorted(glob.glob(os.path.join(root, "*", "work", "store", "**", "load.json"), recursive=True)):
        lane, _, _, *rel = os.path.relpath(os.path.dirname(path), root).split(os.sep)
        name = rel[0]
        if lane == "text":
            backend, config, *vec = rel[1].split(".")
            name = ".".join([backend, config, rel[0], *vec])
        peak = peak_of(read_json(path))
        if peak:
            out[f"{lane}|{name}"] = math.ceil(peak)
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["peaks"]:
        print(json.dumps(peaks_of_root(argv[1]), indent=1, sort_keys=True))
        return 0
    cut = argv.index("--")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--units", required=True)
    ap.add_argument("--budget-gb", type=float, required=True)
    ap.add_argument("--margin-mb", type=int, required=True)
    ap.add_argument("--cap-gb", type=float, required=True)
    ap.add_argument("--out", required=True, help="the log of each load, and failed.tsv")
    ap.add_argument("--peaks")
    a = ap.parse_args(argv[:cut])
    with open(a.units, encoding="utf-8") as f:
        units = {(lane, name): work for lane, name, work in (line.split("\t") for line in f.read().splitlines())}
    cfg = worker_sets.queue_config(a.budget_gb, a.margin_mb, worker_sets.MIXED_ONE_CLIENT_CORES)
    ends = run(
        units,
        argv[cut + 1 :],
        cfg,
        int(a.cap_gb * 1024),
        a.out,
        read_json(a.peaks, {}) if a.peaks else {},
        cpu_stat=read_stat,
        throttle_read=sq.sysfs_throttle_ms,
    )
    failed = [c.replace("|", "\t") for c, e in ends.items() if e == "failed"]
    with open(os.path.join(a.out, "failed.tsv"), "w", encoding="utf-8") as f:
        f.writelines(f"{line}\tload\n" for line in failed)
    for c, e in sorted(ends.items()):
        if e:
            print(f"loads: {c}: {e}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
