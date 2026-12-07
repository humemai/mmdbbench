#!/usr/bin/env python3
"""native_ab.py: interleaved A/B of the JPype backend (A) against the native backend (B), analysed with tools/ab.py.

  python3 native_ab.py --cores 12,13 --work /path/to/scratch [--figures a,b] [--min-pairs 10] [--max-rounds 20] [--dry]

Per figure: a fresh process per run, arms interleaved A B / B A on the same cores (taskset), round 0 is warm-up (ab.py drops it),
tools/quiet_gate.py before every run, a thermal gate when a thermal zone is readable, sidecar fields t0/t1/pkg_c/throttle_ms for
ab.py. Rounds continue until the figure has --min-pairs clean pairs (ab.py's own verdict count) or --max-rounds. Resumable.
Output: <work>/ab/<figure>.jsonl, <work>/ab/<figure>.verdict.txt (ab.py --noise), and a summary on stdout.
ratio = B/A: above 1 means native is slower. Every claim goes through the interval ab.py prints, never a single percentage.

Arms: A = JPype (ARCADEDB_BACKEND unset), B = native (ARCADEDB_BACKEND=native, ARCADEDB_NATIVE_LIB=--lib). Same Python, same
source tree (--src, put first on PYTHONPATH), same cores. Parametrize for mini's P-cores with --cores.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.abspath(os.path.join(HERE, "..", "..", "tools"))
FIGURES = ["cold_open_first_query", "point_lookup", "batch_insert_100k", "tpch_agg", "vector_search", "cypher_2hop"]

p = argparse.ArgumentParser()
p.add_argument("--cores", default="12,13")
p.add_argument("--work", required=True)
p.add_argument("--src", default=os.environ.get("NATIVE_AB_SRC"), help="bindings/python/src of the native-spike branch")
p.add_argument("--lib", default=os.environ.get("ARCADEDB_NATIVE_LIB"), help="path to libarcadedb.so")
p.add_argument("--python", default=sys.executable)
p.add_argument("--figures", default=",".join(FIGURES))
p.add_argument("--min-pairs", type=int, default=10)
p.add_argument("--max-rounds", type=int, default=20)
p.add_argument("--gate-c", type=int, default=int(os.environ.get("GATE_C", "65")))
p.add_argument("--thermal-zone", default=os.environ.get("THERMAL_ZONE", "/sys/class/thermal/thermal_zone1/temp"))
p.add_argument("--noise", default=os.path.expanduser("~/build-scratch/laptop_noise.jsonl"), help="tools/laptop_noise.py log (ab.py --noise)")
p.add_argument("--dry", action="store_true", help="tiny sizes, 2 rounds, no gates: checks the script, produces no figure")
a = p.parse_args()
if not a.src or not a.lib:
    sys.exit("--src and --lib (or NATIVE_AB_SRC and ARCADEDB_NATIVE_LIB) are required")

work = os.path.abspath(a.work)
out = os.path.join(work, "ab-dry" if a.dry else "ab")
os.makedirs(out, exist_ok=True)
base_db = os.path.join(work, "base-db-dry" if a.dry else "base-db")
cores = [int(c) for part in a.cores.split(",") for c in ([part] if "-" not in part else map(str, range(int(part.split("-")[0]), int(part.split("-")[1]) + 1)))]
env_common = dict(os.environ, PYTHONPATH=a.src, PYTHONUNBUFFERED="1")


def arm_env(arm):
    e = dict(env_common)
    if arm == "B":
        e.update(ARCADEDB_BACKEND="native", ARCADEDB_NATIVE_LIB=os.path.abspath(a.lib))
    else:
        e.pop("ARCADEDB_BACKEND", None)
    return e


def temp_c():
    try:
        return int(open(a.thermal_zone).read()) // 1000
    except OSError:
        return 0


def throttle_ms():
    s = 0
    for c in cores:
        try:
            s += int(open(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_total_time_ms").read())
        except OSError:
            pass
    return s


def gate():
    if a.dry:
        return
    if subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "quiet_gate.py"), "30", "900"]).returncode != 0:
        print("quiet gate timed out; running anyway (ab.py judges the round)", file=sys.stderr)
    t0 = time.time()
    while temp_c() > a.gate_c and time.time() - t0 < 600:
        time.sleep(5)


def prep():
    if os.path.isdir(base_db):
        return
    print("prep: building the shared database (untimed)", flush=True)
    e = arm_env("A")
    r = subprocess.run(["taskset", "-c", a.cores, a.python, os.path.join(HERE, "prep.py"), base_db] + (["--dry"] if a.dry else []), env=e)
    if r.returncode != 0:
        shutil.rmtree(base_db, ignore_errors=True)
        sys.exit("prep failed")


def run_one(fig, arm, rnd):
    gate()
    scratch = os.path.join(work, f"run-{fig}-{arm}-{rnd}")
    shutil.rmtree(scratch, ignore_errors=True)
    shutil.copytree(base_db, scratch)  # outside the timed window
    cmd = ["taskset", "-c", a.cores, "nice", "-n", "0", a.python, os.path.join(HERE, "worker.py"), fig, scratch] + (["--dry"] if a.dry else [])
    t_start, p0, m0 = time.time(), temp_c(), throttle_ms()
    r = subprocess.run(cmd, env=arm_env(arm), capture_output=True, text=True)
    t_end = time.time()
    shutil.rmtree(scratch, ignore_errors=True)
    m = re.search(r"RESULT figure=\S+ value=([0-9.]+)", r.stdout)
    if not m:
        print(f"{fig} {arm} r{rnd}: no RESULT\n{r.stdout[-400:]}\n{r.stderr[-800:]}", file=sys.stderr)
        return None
    return {"round": rnd, "arm": arm, "value": float(m.group(1)), "pkg_c": p0, "throttle_ms": throttle_ms() - m0, "t0": t_start, "t1": t_end}


def clean_pairs(fig):
    cmd = [sys.executable, os.path.join(TOOLS, "ab.py"), os.path.join(out, f"{fig}.jsonl")]
    if os.path.exists(a.noise) and not a.dry:
        cmd += ["--noise", a.noise]
    r = subprocess.run(cmd, capture_output=True, text=True)
    m = re.search(r"clean pairs (\d+)", r.stdout)
    return (int(m.group(1)) if m else 0), r.stdout


def done_runs(fig):
    path = os.path.join(out, f"{fig}.jsonl")
    if not os.path.exists(path):
        return set()
    return {(r["round"], r["arm"]) for r in (json.loads(l) for l in open(path) if l.strip())}


prep()
for fig in [f for f in a.figures.split(",") if f]:
    have = done_runs(fig)
    rnd = 0
    last = 1 if a.dry else a.max_rounds
    while rnd <= last:
        order = ("A", "B") if rnd % 2 == 0 else ("B", "A")
        for arm in order:
            if (rnd, arm) in have:
                continue
            row = run_one(fig, arm, rnd)
            if row:
                with open(os.path.join(out, f"{fig}.jsonl"), "a") as f:
                    f.write(json.dumps(row) + "\n")
                print(f"{fig} r{rnd} {arm}: {row['value']:.4f}s", flush=True)
        rnd += 1
        if rnd > 1 and not a.dry:
            n, _ = clean_pairs(fig)
            if n >= a.min_pairs:
                break
    n, text = clean_pairs(fig)
    open(os.path.join(out, f"{fig}.verdict.txt"), "w").write(text)
    print(f"##### {fig} (B/A > 1: native slower)\n{text}", flush=True)
