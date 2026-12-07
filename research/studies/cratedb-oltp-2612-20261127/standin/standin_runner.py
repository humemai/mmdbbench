#!/usr/bin/env python3
"""standin_runner.py: the stand-in of the laptop dry run, given to cell_driver.py as CMP_FAKE_ENGINE. Never a result, never shipped in a study folder.

It runs the REAL runner.main() of the kit's tree (the working directory): its argument rules, ARM_RUNS, the durability flag, the pin refusals and
its own row writing. Only what needs a bench host is replaced: run_cell, the CPU idle-state hold, and every call of an external container program,
which is answered inside this process, so no such program is ever started.

The row of a cell is a copy of the measured 6.4.6 row of the same durability class and repetition (STANDIN_TEMPLATE, a rows file), relabelled to the
new version, image, pin and run id. Its numbers are the old ones and mean nothing.

  STANDIN_FAIL=<durability class>   the cell of that class returns an error row
  STANDIN_BREAK=<field>=<value>     one field of every row is overwritten (to see the driver refuse it)
  STANDIN_CALLS=<file>              every intercepted container call is appended there
"""
import contextlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

NEW_VERSION = "CrateDB 6.4.7"
NEW_IMAGE = "crate@sha256:978bd9be5585eef8dc11d29043c858278ef25fb0ec3b160c2c18bea0da9115b8"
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
            if '"cratedb_tpc"' not in line:
                continue
            r = json.loads(line)
            if (r.get("backend"), r.get("scale"), r.get("workload"), r.get("engine_version")) == ("cratedb_tpc", "tpch1", "oltp", "CrateDB 6.4.6"):
                out[(r.get("durability_class") or "relaxed", int(r["rep"]))] = r
    return out


def _cell(job, rep, scale, cpuset, tier, net_name):
    if (job["lane"], job["backend"], job["workload"], scale) != ("l1tpc", "cratedb_tpc", "oltp", "tpch1"):
        raise SystemExit(f"stand-in: a cell this kit does not run: {job} {scale}")
    cls = os.environ.get("BENCH_DURABILITY", "relaxed")
    row = dict(_templates()[(cls, rep)])
    suffix = "" if cls == "relaxed" else f"_d{cls}"
    row.update(run_id=f"standin_{job['run_id']}_{scale}_r{rep}{suffix}", engine_commit=runner._LOCAL_ENGINE_COMMIT, engine_version=NEW_VERSION,
               server_image_ref=NEW_IMAGE, server_image=NEW_IMAGE.split("@")[1], ts_utc=datetime.now(timezone.utc).isoformat(), rep=rep,
               durability_class=cls, cpuset=cpuset, tier=tier, bench_host=os.environ.get("BENCH_HOST"))
    if os.environ.get("STANDIN_FAIL") == cls:
        row.update(rc=1, error="stand-in: forced failure")
    broken = os.environ.get("STANDIN_BREAK", "")
    if broken:
        field, _, value = broken.partition("=")
        row[field] = value
    return row


runner.run_cell = _cell
runner.CpuDmaLatencyHold = lambda *a, **k: _Hold()

if __name__ == "__main__":
    print("[standin_runner] the real runner.main of", runner.__file__, "with run_cell replaced:", " ".join(sys.argv[1:]), flush=True)
    sys.exit(runner.main())
