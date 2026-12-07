#!/usr/bin/env python3
"""standin_runner.py: the stand-in of the laptop dry run, given to cell_driver.py as CMP_FAKE_ENGINE. Never a result, never shipped in a study folder.

It runs the REAL runner.main() of the kit's tree (the working directory): its argument rules, ARM_RUNS, the cap from --timeout, the pin refusals and its
own row writing. Only what needs a bench host is replaced: run_cell, the CPU idle-state hold, the lifecycle database directory, and every call of an
external container program, which is answered inside this process, so no such program is ever started.

The row of a cell is a copy of the October row of the same size and workload (STANDIN_TEMPLATE, a rows file; a cell October's file lacks takes the
lc100k row), relabelled to this pin, repetition, and run. Its numbers are the old ones and mean nothing. lc_iters and lc_warmup are read from the
environment with the lane's own defaults (3 and 1), so a missing stage environment shows on the row as it would on the bench host.

  STANDIN_TIMEOUT=<scale/workload,...>  these cells end at the cap the runner was given (the error text the runner writes)
  STANDIN_FAIL=<scale/workload>         this cell returns an error row
  STANDIN_BREAK=<field>=<value>         one field of every row is overwritten (to see the driver refuse it)
  STANDIN_CELLS=<file>                  one line per cell run: rep, cell, cap, iterations, warm-up, durability, cpuset
  STANDIN_CALLS=<file>                  every intercepted container call is appended there
  STANDIN_LCDB=<folder>                 stands in for the host directory of the lane's databases
"""
import contextlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

CONTAINER_PROGRAMS = ("docker", "podman")

_real_run, _real_popen, _real_check_output = subprocess.run, subprocess.Popen, subprocess.check_output


def _program(cmd):
    first = cmd[0] if isinstance(cmd, (list, tuple)) else str(cmd).split()[0]
    return os.path.basename(str(first))


def _note(cmd):
    path = os.environ.get("STANDIN_CALLS")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(" ".join(str(c) for c in cmd[1:]) + "\n")


def _answer(cmd, kw):
    _note(cmd)
    out = "sha256:" + "0" * 64 + "\n" if "inspect" in cmd else ""
    text = kw.get("text") or kw.get("universal_newlines") or kw.get("encoding")
    return out if text else out.encode()


def _run(cmd, *a, **kw):
    if _program(cmd) in CONTAINER_PROGRAMS:
        out = _answer(cmd, kw)
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr=out[:0])
    return _real_run(cmd, *a, **kw)


def _check_output(cmd, *a, **kw):
    if _program(cmd) in CONTAINER_PROGRAMS:
        return _answer(cmd, kw)
    return _real_check_output(cmd, *a, **kw)


class _NoContainerPopen(_real_popen):
    def __init__(self, cmd, *a, **kw):
        if _program(cmd) in CONTAINER_PROGRAMS:
            raise SystemExit(f"stand-in: an unanswered container call: {cmd}")
        super().__init__(cmd, *a, **kw)


subprocess.run, subprocess.check_output, subprocess.Popen = _run, _check_output, _NoContainerPopen

sys.path.insert(0, os.getcwd())
import runner  # noqa: E402


class _Hold(contextlib.AbstractContextManager):
    def __exit__(self, *exc):
        return None

    def stamp(self, row):
        return None


def _templates():
    out = {}
    with open(os.environ["STANDIN_TEMPLATE"], encoding="utf-8") as fh:
        for line in fh:
            if '"surrealdb_lifecycle"' not in line:
                continue
            r = json.loads(line)
            if r.get("backend") == "surrealdb_lifecycle" and not r.get("error"):
                out[(r["scale"], r["workload"])] = r
    return out


def _cell(job, rep, scale, cpuset, tier, net_name):
    if (job["lane"], job["backend"]) != ("lifecycle", "surrealdb_lifecycle"):
        raise SystemExit(f"stand-in: a cell this kit does not run: {job} {scale}")
    wl = job["workload"]
    t = _templates()
    row = dict(t.get((scale, wl)) or t[("lc100k", wl)])
    cap = runner.TIMEOUT_BY_SCALE[scale]
    iters, warmup = int(os.environ.get("BENCH_LC_ITERS", "3")), int(os.environ.get("BENCH_LC_WARMUP", "1"))
    cls = os.environ.get("BENCH_DURABILITY", "relaxed")
    row.update(run_id=f"standin_{job['run_id']}_{scale}_r{rep}", scale=scale, rep=rep, mem_cap=runner.MEM_BY_SCALE[scale],
               engine_commit=runner._LOCAL_ENGINE_COMMIT, ts_utc=datetime.now(timezone.utc).isoformat(), durability_class=cls, cpuset=cpuset,
               tier=tier, bench_host=os.environ.get("BENCH_HOST"), instrument=os.environ.get("BENCH_INSTRUMENT"), lc_iters=iters, lc_warmup=warmup,
               image="dbbench:client", rc=0)
    cell = f"{scale}/{wl}"
    if cell in os.environ.get("STANDIN_TIMEOUT", "").split(","):
        row.update(rc=-1, error=f"timeout_after_{cap}s")
    if os.environ.get("STANDIN_FAIL") == cell:
        row.update(rc=1, error="stand-in: forced failure")
    broken = os.environ.get("STANDIN_BREAK", "")
    if broken:
        field, _, value = broken.partition("=")
        row[field] = value
    log = os.environ.get("STANDIN_CELLS")
    if log:
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(f"{rep}\tlifecycle/{scale}/surrealdb_lifecycle/{wl}\t{cap}\t{iters}\t{warmup}\t{cls}\t{cpuset}\n")
    return row


runner.run_cell = _cell
runner.CpuDmaLatencyHold = lambda *a, **k: _Hold()
runner.LC_HOST_DIR = os.environ["STANDIN_LCDB"]

if __name__ == "__main__":
    print("[standin_runner] the real runner.main of", runner.__file__, "with run_cell replaced:", " ".join(sys.argv[1:]), flush=True)
    sys.exit(runner.main())
