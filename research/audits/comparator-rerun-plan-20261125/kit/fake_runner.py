#!/usr/bin/env python3
"""A fake engine for the laptop rehearsal of cell_driver.py (CMP_LOCAL=1 CMP_FAKE_ENGINE="python3 fake_runner.py"). Never a result, never shipped in a kit.

Writes one row per call into results/<--results-file> of the tree it runs in (cwd). FAKE_FAIL=<backend>:<workload> makes that cell exit 1,
FAKE_TIMEOUT=<backend>:<workload> prints the runner's timeout line and exits 1, FAKE_LIST=1 prints its own cpuset and flags.
"""
import json
import os
import sys

if os.environ.get("FAKE_REAL_RUNNER"):
    # the REAL runner.py of the tree (its import, its argument rules, its pin refusals, its row writing) with only the cell itself faked: what a claim
    # meets before the first container starts. Needs a fake `docker` first on PATH.
    import contextlib
    sys.path.insert(0, os.getcwd())
    import runner

    class _Hold(contextlib.AbstractContextManager):
        def __exit__(self, *exc):
            return None

        def stamp(self, row):
            return None

    def _cell(job, rep, scale, shard, tier, net_name):
        return {"run_id": f"fake_{job['backend']}_{job['workload']}_r{rep}", "engine_commit": runner._LOCAL_ENGINE_COMMIT, "lane": job["lane"], "scale": scale,
                "workload": job["workload"], "backend": job["backend"], "rep": rep, "rc": 0, "cpuset": shard}

    runner.run_cell = _cell
    runner.CpuDmaLatencyHold = lambda *a, **k: _Hold()
    runner.main()
    sys.exit(0)

a = sys.argv[1:]
g = lambda k: a[a.index(k) + 1] if k in a else ""
be, wl, rep = g("--backends"), g("--workloads"), int((g("--only-reps") or "1").split(",")[0])
key = f"{be}:{wl}"
print("fake runner", " ".join(a), "BENCH_CPUSET=" + os.environ.get("BENCH_CPUSET", ""))
if os.environ.get("FAKE_TIMEOUT") == key:
    print("  [1/1] fake 3s (x) -> timeout_after_5s")
    sys.exit(1)
if os.environ.get("FAKE_FAIL") == key:
    print("traceback: fake failure")
    sys.exit(1)
if g("--driver"):
    os.makedirs(os.path.join("results", g("--driver-out-dir")), exist_ok=True)
    open(os.path.join("results", g("--driver-out-dir"), f"mp_{be}_b{rep}.json"), "w").write("{}")
os.makedirs("results", exist_ok=True)
with open(os.path.join("results", g("--results-file")), "a") as fh:
    fh.write(json.dumps({"lane": g("--lanes"), "scale": g("--scale"), "workload": wl, "backend": be, "rep": rep, "cpuset": os.environ.get("BENCH_CPUSET")}) + "\n")
