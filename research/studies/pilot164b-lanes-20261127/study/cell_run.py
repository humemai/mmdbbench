#!/usr/bin/env python3
"""cell_run.py: the target of a unit of the new pilot of mmdbbench#164: one comparator cell, run as the comparator rerun of 2026-11-25..27 ran it. Stdlib only.

One unit is one `runner.py` call from the frozen tree of that rerun (repo/experiments, its harness commit in config.env), with the flags and environment its
cell_driver.py builds (--tier paper --workers 1 --timeout <cap> [--durability strict] --only-reps 1 --reps 3), on the cores of the lane (BENCH_CPUSET).
The cell, its cap and its per-size environment come from the tree's own generator through cell_driver.py's functions. The figure is the cell's wall time in
seconds, read from the runner's line `[1/1] <run id> <secs>s (<cpuset>) -> ok`. The row the runner wrote is checked before the figure counts.

Pins: the harness commit, the release pair that the rerun stamped (config.env), and the image ids of every image of the targets: the smoke writes them into
../pilot164b-images.lock.json and every data claim refuses an id that differs from it.

`cell_run.py --list` prints the command of every target and runs nothing; `--guards` runs the stage guards (data file checks) of the targets.
PILOT_CELL_RUNNER (a command that stands in for lane_runner.py) and PILOT_DOCKER (stands in for docker) are test hooks; rows made with them say so.
"""
import importlib.util
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT_S = 3600  # the longest a unit may take; neighbours cover the target for this plus 900 s
LINE = re.compile(r"\[\d+/\d+\] (\S+) ([0-9]+\.[0-9]+)s \(([0-9,\-]+)\) -> (.*)$", re.M)
_STATE = {}


class CellError(Exception):
    """The cell cannot run, or what it wrote does not count."""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_config():
    return {"timeout_s": TIMEOUT_S}


def targets():
    with open(os.path.join(HERE, "targets.json"), encoding="utf-8") as fh:
        return {t["id"]: t for t in json.load(fh)["targets"]}


def test_hooks():
    return any(os.environ.get(k) for k in ("PILOT_CELL_RUNNER", "PILOT_DOCKER"))


def driver():
    """cell_driver.py of the comparator kit and the generator of its frozen tree (the import changes the working directory to repo/experiments)."""
    if "driver" not in _STATE:
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        spec = importlib.util.spec_from_file_location("cmp_cell_driver", os.path.join(HERE, "cell_driver.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _STATE["driver"] = (mod,) + tuple(mod.load_generator())
    return _STATE["driver"]


def image_id(name):
    docker = shlex.split(os.environ.get("PILOT_DOCKER") or "docker")
    p = subprocess.run(docker + ["image", "inspect", "--format", "{{.Id}}", name], capture_output=True, text=True, timeout=60)
    return p.stdout.strip() if p.returncode == 0 and p.stdout.strip() else None


def lock_path():
    return os.path.join(os.path.dirname(HERE), "pilot164b-images.lock.json")


def preflight(data_leg, lock=None):
    """The pins against this host. Returns the facts; raises CellError with every problem. A data leg needs the lock file the smoke wrote."""
    lock = lock or lock_path()
    problems = []
    cd, M, runner, cap_rule = driver()
    pair, pair_ok, pair_text = cd.release_pair_env(bool(test_hooks()))
    if not pair_ok:
        problems.append("release pair: " + pair_text)
    names = sorted({n for t in targets().values() for n in t["images"]})
    ids = {n: image_id(n) for n in names}
    problems += [f"image {n} is absent" for n, i in ids.items() if i is None]
    if os.path.isfile(lock):
        with open(lock, encoding="utf-8") as fh:
            locked = json.load(fh)
        problems += [f"image {n} is {i}, the lock file of the smoke says {locked.get(n)}" for n, i in ids.items() if i is not None and locked.get(n) != i]
    elif data_leg:
        problems.append(f"no lock file {lock}: the smoke runs first and writes it")
    if problems:
        raise CellError("; ".join(problems))
    if not os.path.isfile(lock):
        with open(lock + ".new", "w", encoding="utf-8") as fh:
            json.dump(ids, fh, indent=1, sort_keys=True)
        os.replace(lock + ".new", lock)
    return {"pair": pair, "pair_text": pair_text, "images": ids}


def cell_call(t, cpus_text, pair, gate, results_file):
    """(argv of runner.py, environment) for target t, as cell_driver.main builds them."""
    cd, M, runner, cap_rule = driver()
    group = {"arms": [t["backend"]], "cells": [{"backend": t["backend"], "lane": t["lane"], "scale": t["scale"], "mem_gb": t["cap_gib"], "workloads": [t["workload"]]}]}
    cells, _ = cd.select_cells(M, group, [t["backend"]])
    found = [c for _, c in cells if c.label == t["label"] and c.kind == "lane"]
    if len(found) != 1:
        raise CellError(f"the generator stages {len(found)} cells with the label {t['label']!r}")
    c = found[0]
    strict = c.cls == "strict"
    cap = runner.TIMEOUT_BY_SCALE[c.scale]
    cut = cap_rule.rule_cap(c.lane, c.scale, c.workload, "strict" if strict else "", cap_rule.load())
    if cut is not None and cut < cap:
        cap = cut
    env = dict(os.environ, BENCH_INSTRUMENT=M.INSTRUMENT, BENCH_DATA=os.path.expanduser("~/bench-data"), BENCH_HOST=os.environ.get("BENCH_HOST", "mini"),
               BENCH_CPUSET=cpus_text, BENCH_GRAPH_SOURCE="ldbc", BENCH_ALLOW_DEV="0", PATH=os.path.expanduser("~/.local/bin") + os.pathsep + os.environ.get("PATH", ""))
    for k in ("ARCADEDB_WHEEL", "ARCADEDB_SERVER_IMAGE", "ARCADEDB_ENGINE_COMMIT", "ARCADEDB_NATIVE_SERVER_IMAGE", "BENCH_SERVER_BUILD"):
        env.pop(k, None)
    env.update(pair)
    for e in M.SCALE_ENV.get((c.lane, c.scale), []):
        k, _, v = e.partition("=")
        env[k] = v
    for e, arm in M.ARM_OF_ENV.items():
        if arm and arm == c.arm:
            k, _, v = e.partition("=")
            env[k] = v
    env.update(BENCH_PRECELL_GATE_TEMP_C="" if gate.get("temp") is None else f"{gate['temp']:.0f}", BENCH_PRECELL_GATE_WAIT_S=str(int(gate["waited"])),
               BENCH_PRECELL_GATE_OK="true" if gate["ok"] else "false", BENCH_PRECELL_GATE_MAX_C=str(int(gate.get("max_c", 70))))
    argv = ["--lanes", c.lane, "--scale", c.scale, "--backends", c.backend, "--workloads", c.workload, "--tier", "paper", "--workers", "1", "--timeout", str(cap)]
    if strict:
        argv += ["--durability", "strict"]
    argv += ["--only-reps", "1", "--reps", "3", "--results-file", results_file]
    return argv, env, cap


def cpu_list(text):
    out = set()
    for part in str(text).split(","):
        a, _, b = part.strip().partition("-")
        if a.isdigit():
            out.update(range(int(a), int(b or a) + 1))
    return sorted(out)


def check_row(t, cpus_text, rows):
    """Why the row of the runner does not count; (row, []) when it does."""
    mine = [r for r in rows if r.get("backend") == t["backend"] and str(r.get("scale")) == t["scale"] and r.get("rep") == 1]
    if len(mine) != 1:
        return None, [f"{len(mine)} rows of {t['backend']} {t['scale']} rep 1 in the results file, expected 1"]
    row, why = mine[0], []
    if row.get("error") or row.get("rc") != 0:
        why.append(f"the row has rc {row.get('rc')} and error {str(row.get('error'))[:80]}")
    if (row.get("durability_class") or "relaxed") != t["durability"]:
        why.append(f"durability {row.get('durability_class')}, expected {t['durability']}")
    if cpu_list(row.get("cpuset")) != cpu_list(cpus_text):
        why.append(f"the containers ran on cores {row.get('cpuset')}, the lane is {cpus_text}")
    for key in ("engine_version", "server_image_ref"):
        if t.get(key) and row.get(key) != t[key]:
            why.append(f"{key} {row.get(key)!r}, expected {t[key]!r}")
    return row, why


def run(facts, cell, cpus_text, outdir, label, gate):
    """One run of target `cell`. Returns {"value": wall seconds, "extra": {...}}; raises CellError when it does not count."""
    t = targets()[cell]
    cd, M, runner, cap_rule = driver()
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", label)
    results_file = f"runs_pilot164b_{safe}.jsonl"
    argv, env, cap = cell_call(t, cpus_text, facts["pair"], gate, results_file)
    fake = os.environ.get("PILOT_CELL_RUNNER")
    command = (shlex.split(fake) if fake else [sys.executable, os.path.join(HERE, "lane_runner.py")]) + argv
    cwd = outdir if fake else cd.EXP
    results = os.path.join(cwd, "results", results_file)
    if os.path.exists(results):
        raise CellError(f"{results} exists: a unit never appends to the rows of an earlier run")
    os.makedirs(os.path.join(outdir, "logs"), exist_ok=True)
    log = os.path.join(outdir, "logs", safe + ".log")
    with open(log, "w", encoding="utf-8") as fh:
        fh.write("$ " + " ".join(shlex.quote(x) for x in command) + "\n")
        fh.flush()
        try:
            rc = subprocess.run(command, cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT, timeout=TIMEOUT_S + 600).returncode
        except subprocess.TimeoutExpired as exc:
            raise CellError(f"the runner did not end within {TIMEOUT_S + 600} s") from exc
    with open(log, encoding="utf-8", errors="replace") as fh:
        lines = LINE.findall(fh.read())
    if rc != 0:
        raise CellError(f"runner exit {rc}, see {log}")
    if len(lines) != 1 or lines[0][3].strip() != "ok":
        raise CellError(f"expected one cell line ending in ok, found {[x[3] for x in lines]}, see {log}")
    with open(results, encoding="utf-8") as fh:
        rows = [json.loads(x) for x in fh if x.strip()]
    row, why = check_row(t, cpus_text, rows)
    if why:
        raise CellError("; ".join(why))
    keep = ("run_id", "engine_version", "durability_class", "cpuset", "build_s", "oltp_total_s", "mem_cap", "host_throttle_total_ms_start", "host_throttle_total_ms_end")
    extra = {"cell_" + k: row[k] for k in keep if k in row}
    extra.update({"cell_results_file": results_file, "cell_results_sha256": sha256_file(results), "cell_images": facts["images"],
                  "cell_harness_commit": os.environ.get("COMMIT"), "cell_cap_s": cap})
    # the copy beside the rows of the claim, so that pulling a claim folder pulls everything
    with open(os.path.join(outdir, "logs", results_file), "w", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r, sort_keys=True) + "\n" for r in rows)
    return {"value": float(lines[0][1]), "extra": extra}


def main():
    if "--list" not in sys.argv and "--guards" not in sys.argv:
        print(__doc__, file=sys.stderr)
        return 2
    cd, M = driver()[0], driver()[1]
    if "--guards" in sys.argv:  # the stage guards of the targets' cells, as cell_driver.py runs them: bash checks that the data files are there
        want = {(t["lane"], t["scale"], t["backend"]) for t in targets().values()}
        guards = []
        for t in targets().values():
            group = {"arms": [t["backend"]], "cells": [{"backend": t["backend"], "lane": t["lane"], "scale": t["scale"], "mem_gb": t["cap_gib"], "workloads": [t["workload"]]}]}
            for spec, _ in cd.select_cells(M, group, [t["backend"]])[0]:
                guards += [g for g in spec[5] if g not in guards]
        env = dict(os.environ, BENCH_DATA=os.path.expanduser("~/bench-data"))
        g = subprocess.run(["bash", "-c", "say() { echo \"$*\"; }\nID=preflight\n" + "\n".join(guards)], cwd=cd.EXP, env=env, capture_output=True, text=True)
        print(f"{len(guards)} guards over {len(want)} cells: exit {g.returncode}\n{g.stdout}{g.stderr}")
        return g.returncode
    pair = cd.release_pair_env(True)[0]
    for tid, t in sorted(targets().items()):
        argv, _, _ = cell_call(t, "0,2", pair, {"ok": True, "waited": 0, "temp": None}, "x.jsonl")
        print(tid + "\t" + " ".join(shlex.quote(x) for x in argv))
    return 0


if __name__ == "__main__":
    sys.exit(main())
