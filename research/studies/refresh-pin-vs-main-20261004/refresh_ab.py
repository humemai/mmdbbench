#!/usr/bin/env python3
"""Pin-vs-main A/B of ArcadeDB's EMBEDDED arms on the laptop (relative only).

Runs each lane module the way runner.py's run_cell() does for an embedded arm
(same image entrypoint, same --out / PROBE_OUT contract, same env names), but
in our own `docker run` so that:
  * the cpuset is 0-3 (the laptop's P cores) instead of the runner's 0-11,
  * there is no host lock and no sweep_orphans() (other agents' containers on
    this laptop are left alone; ours carry label refresh-ab=1, not dbbench=1),
  * nothing is written into the repository: /work is a `git archive HEAD`
    copy of benchmarks/experiments under ~/build-scratch/refresh/exp.

Arms differ ONLY in the image: refresh-arcadedb:{pin,new}, both FROM the same
dbbench:arcadedb base, each with a wheel built by bindings/python/scripts/
build.sh from the same HEAD bindings source and a different jar directory.

Order per cell: rep1 pin, rep1 new, rep2 pin, rep2 new, rep3 pin, rep3 new.
Never published, never merged into runs.jsonl, never copied to mini.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

NOTES = os.path.dirname(os.path.abspath(__file__))
W = os.path.expanduser("~/build-scratch/refresh/exp/benchmarks/experiments")
DATA = os.path.expanduser("~/bench-data")
CPUSET = "0-3"          # P cores (5.1-5.2 GHz); 4-15 are E / low-power E cores
MEM = "8g"
HEAP = "4g"
IMAGES = {"pin": "refresh-arcadedb:pin", "new": "refresh-arcadedb:new"}
# What each arm's ENGINE reports as its buildNumber (proved in PROOFS.md by the
# engine itself, not taken from a plan). Stamped as ARCADEDB_ENGINE_COMMIT so
# any in-container record names it too.
COMMITS = {"pin": "417314c18da782620463bc7c09ac6bd34ac6fbda",
           "new": "aad6c99673df78b55f715888737088c515d5ce7f"}
ROWS = os.path.join(NOTES, "rows.jsonl")
LOGS = os.path.join(NOTES, "logs")
RAWD = os.path.join(NOTES, "raw")

# cell id -> how to run it. `driver` cells are the multipass overlays the dense
# and sparse TABLES read (make_october_stages.OVERLAY); lane cells write --out.
CELLS = {
    # documents OLTP: TPC-H ingest + TPC-C-style transactions + CRUD
    "docs_oltp_sf0.01": dict(script="l1_tpc.py", backend="arcadedb_embedded",
                             workload="oltp", scale="micro",
                             env={"BENCH_TPC_SF": "0.01"}, timeout=900),
    "docs_oltp_sf0.1": dict(script="l1_tpc.py", backend="arcadedb_embedded",
                            workload="oltp", scale="micro",
                            env={"BENCH_TPC_SF": "0.1"}, timeout=1800),
    # graph interactive on LDBC SF1 persons+knows (the published small size)
    "graph_oltp_sf1": dict(script="l2_graph.py", backend="arcadedb_graph_embedded",
                           workload="oltp", scale="sf1",
                           env={"BENCH_GRAPH_SOURCE": "ldbc"}, timeout=1800),
    "graph_oltp_micro": dict(script="l2_graph.py", backend="arcadedb_graph_embedded",
                             workload="oltp", scale="micro", env={}, timeout=900),
    # time series ts100 (the published small size), qOC's settle
    "ts_native_ts100": dict(script="l4_tsbs.py", backend="arcadedb_ts_native",
                            workload="ingest", scale="ts100",
                            env={"BENCH_TS_SETTLE_S": "90"}, timeout=3600),
    "ts_doc_ts100": dict(script="l4_tsbs.py", backend="arcadedb_ts_doc",
                         workload="ingest", scale="ts100",
                         env={"BENCH_TS_SETTLE_S": "90"}, timeout=5400),
    # dense: 100k SIFT subset (exact GT by brute force), lane row = ingest+index
    "dense_fp32_tiny": dict(script="l3d_dense.py", backend="arcadedb_dense_embedded",
                            workload="search", scale="tiny",
                            env={"BENCH_DENSE_DATA": "/data/dense1m"}, timeout=1800),
    "dense_int8_tiny": dict(script="l3d_dense.py", backend="arcadedb_dense_embedded_int8",
                            workload="search", scale="tiny",
                            env={"BENCH_DENSE_DATA": "/data/dense1m"}, timeout=1800),
    # sparse: BigANN base_small (100k, the published smallest tier), overlay driver
    "sparse_int8_tiny": dict(driver="sparse_multipass_driver.py",
                             backend="arcadedb_sparse_embedded", scale="tiny",
                             env={"BENCH_SPARSE_SOURCE": "bigann",
                                  "BENCH_SPARSE_DATA": "/data/bigann"}, timeout=1800),
    "sparse_fp32_tiny": dict(driver="sparse_multipass_driver.py",
                             backend="arcadedb_sparse_embedded_fp32", scale="tiny",
                             env={"BENCH_SPARSE_SOURCE": "bigann",
                                  "BENCH_SPARSE_DATA": "/data/bigann"}, timeout=1800),
    # cross-model, 50k products (the published small size)
    "e2_hybrid_50k": dict(script="e2_hybrid.py", backend="arcadedb_e2",
                          workload="hybrid", scale="e2", env={}, timeout=3600),
    # graph analytics on LDBC SF1 persons+knows, GAV on (default) and off
    "graph_olap_sf1_gav": dict(script="l2_graph.py", backend="arcadedb_graph_embedded",
                               workload="olap", scale="sf1",
                               env={"BENCH_GRAPH_SOURCE": "ldbc"}, timeout=3600),
    "graph_olap_sf1_nogav": dict(script="l2_graph.py", backend="arcadedb_graph_embedded",
                                 workload="olap", scale="sf1",
                                 env={"BENCH_GRAPH_SOURCE": "ldbc", "BENCH_GAV": "0"},
                                 timeout=3600),
    # documents analytics at TPC-H SF1 (the published tpch1 size; tpch10 needs
    # ~18 GiB). --scale tpch1 keeps the tier's per-query budget keys; 5
    # iterations instead of 100 (p50 of 5, p99 = max of 5) to fit the laptop
    # window. The cell's own SF1 ingest also gives tpch1 ingest/index numbers.
    "docs_olap_tpch1": dict(script="l1_tpc.py", backend="arcadedb_embedded",
                            workload="olap", scale="tpch1",
                            env={"BENCH_TPC_SF": "1", "BENCH_OLAP_ITER": "5"},
                            timeout=3600),
    # documents analytics (TPC-H Q1/Q6/...)
    "docs_olap_sf0.1": dict(script="l1_tpc.py", backend="arcadedb_embedded",
                            workload="olap", scale="micro",
                            env={"BENCH_TPC_SF": "0.1"}, timeout=1800),
}


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


class AnonSampler(threading.Thread):
    """Peak anon / file / current of the container's cgroup, polled at 0.25 s
    (the runner's CgroupSampler reads the same memory.stat fields)."""

    def __init__(self, cid):
        super().__init__(daemon=True)
        self.path = f"/sys/fs/cgroup/system.slice/docker-{cid}.scope"
        self.peak_anon = 0
        self.peak_current = 0
        self.stop = False
        self.samples = 0

    def run(self):
        while not self.stop:
            try:
                with open(os.path.join(self.path, "memory.stat")) as f:
                    for line in f:
                        k, v = line.split()
                        if k == "anon":
                            self.peak_anon = max(self.peak_anon, int(v))
                            break
                with open(os.path.join(self.path, "memory.current")) as f:
                    self.peak_current = max(self.peak_current, int(f.read()))
                self.samples += 1
            except (FileNotFoundError, ProcessLookupError, ValueError, OSError):
                pass
            time.sleep(0.25)


# The user switched the laptop from power-saver to balanced between side
# samples at 06:19:13.9Z and 06:19:15.96Z (side_env.jsonl). Rows recorded
# before that carry no profile; they are classified by their timestamps.
SWITCH_UTC = "2026-10-04T06:19:14"


def row_profile(r):
    """power-saver | balanced | ... from the row's own snapshots, else from
    its timestamps against the switch; 'straddle' if it spans the switch."""
    p0 = (r.get("env_start") or {}).get("power_profile")
    p1 = (r.get("env_end") or {}).get("power_profile")
    if p0 and p1:
        return p0 if p0 == p1 else "straddle"
    a, b = r.get("ts_start", ""), r.get("ts_end", "")
    if b and b < SWITCH_UTC:
        return "power-saver"
    if a and a > SWITCH_UTC:
        return p0 or p1 or "balanced"
    return "straddle"


def done_keys(profile, tag=None):
    """Only runs measured under THIS profile (and with this tag) count as done."""
    keys = set()
    if os.path.exists(ROWS):
        for line in open(ROWS):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if (r.get("rc") == 0 and not r.get("error") and row_profile(r) == profile
                    and r.get("tag") == tag):
                keys.add((r["cell"], r["arm"], r["rep"]))
    return keys


def env_snapshot():
    """Coordinator, 2026-10-04: 1-minute load, the clock of cpus 0-3, every
    running container, and the active power profile, at each end of a run."""
    def rd(path):
        try:
            return open(path).read().strip()
        except OSError:
            return None
    snap = {"ts": datetime.now(timezone.utc).isoformat(),
            "load1": float(rd("/proc/loadavg").split()[0]),
            "freq_khz_0_3": [int(rd(f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_cur_freq") or 0)
                             for c in range(4)],
            "containers": sh(["docker", "ps", "--format", "{{.Names}}"]).stdout.split()}
    try:
        snap["power_profile"] = sh(["powerprofilesctl", "get"], timeout=10).stdout.strip()
    except Exception as e:  # noqa: BLE001
        snap["power_profile"] = f"unknown ({type(e).__name__})"
    return snap


def others_on_my_cores():
    """Containers not ours whose cpuset overlaps 0-3 (should be none)."""
    bad = []
    for cid in sh(["docker", "ps", "-q"]).stdout.split():
        out = sh(["docker", "inspect", "-f",
                  "{{.Name}} {{.HostConfig.CpusetCpus}} {{index .Config.Labels \"refresh-ab\"}}",
                  cid]).stdout.split()
        if not out:
            continue
        name, cpus = out[0], (out[1] if len(out) > 1 and out[1] != "<no" else "")
        mine = out[-1] == "1"
        if mine:
            continue
        if not cpus:
            bad.append(f"{name}:unpinned")
            continue
        s = set()
        for part in cpus.split(","):
            a, _, b = part.partition("-")
            s.update(range(int(a), int(b or a) + 1))
        if s & {0, 1, 2, 3}:
            bad.append(f"{name}:{cpus}")
    return bad


def run_one(cell_id, arm, rep, profile="power-saver", tag=None):
    c = CELLS[cell_id]
    image = IMAGES[arm]
    image_id = sh(["docker", "image", "inspect", "-f", "{{.Id}}", image]).stdout.strip()
    # power-saver run ids keep their original names; every other profile gets
    # its own suffix so a re-measure never overwrites an earlier raw file.
    run_id = (f"rf_{cell_id}_{arm}_r{rep}" + ("" if profile == "power-saver" else f"_{profile}")
              + (f"_{tag}" if tag else ""))
    env = {"ARCADEDB_ENGINE_COMMIT": COMMITS[arm], "BENCH_DURABILITY": "relaxed",
           "ARCADEDB_HEAP": HEAP, "RUN_LABEL": run_id, "BENCH_IMAGE": image}
    env.update(c["env"])
    if c.get("driver"):
        os.makedirs(os.path.join(W, "results", "mp"), exist_ok=True)
        out_host = os.path.join(W, "results", "mp", f"{run_id}.json")
        env.update({"BENCH_MP_BACKEND": c["backend"], "BENCH_MP_SCALE": c["scale"],
                    "PROBE_OUT": f"/work/results/mp/{run_id}.json"})
        tail = [image, "python", "-u", c["driver"]]
    else:
        out_host = os.path.join(W, "results", "raw", f"{run_id}.json")
        tail = [image, "python", c["script"], "--backend", c["backend"],
                "--workload", c["workload"], "--scale", c["scale"],
                "--out", f"/work/results/raw/{run_id}.json"]
    if os.path.exists(out_host):
        os.unlink(out_host)
    name = f"rf-{arm}-{cell_id.replace('.', '')}-r{rep}-{profile}" + (f"-{tag}" if tag else "")
    sh(["docker", "rm", "-f", name])
    cmd = ["docker", "run", "-d", "--label", "refresh-ab=1", "--name", name,
           "--cpuset-cpus", CPUSET, "--memory", MEM, "--memory-swap", MEM]
    for k, v in env.items():
        cmd += ["-e", f"{k}={v}"]
    cmd += ["-v", f"{W}:/work", "-w", "/work", "-v", f"{DATA}:/data:ro"] + tail
    others = others_on_my_cores()
    env0 = env_snapshot()
    load0 = open("/proc/loadavg").read().split()[:3]
    t_start = datetime.now(timezone.utc).isoformat()
    t0 = time.monotonic()
    r = sh(cmd)
    cid = r.stdout.strip()
    row = {"cell": cell_id, "arm": arm, "rep": rep, "run_id": run_id,
           "backend": c["backend"], "scale": c["scale"],
           "workload": c.get("workload", "driver"), "env": c["env"],
           "image": image, "image_id": image_id, "engine_commit": COMMITS[arm],
           "cpuset": CPUSET, "core_type": "P (cpus 0-3, 5.1-5.2 GHz max)",
           "mem_cap": MEM, "heap": HEAP, "ts_start": t_start,
           "loadavg_start": load0, "others_on_cpuset_0_3": others, "env_start": env0}
    if len(cid) < 12:
        row.update(rc=-2, error=f"docker_run_failed: {r.stderr.strip()[:300]}")
        return row
    samp = AnonSampler(cid)
    samp.start()
    try:
        w = sh(["docker", "wait", cid], timeout=c["timeout"])
        rc = int(w.stdout.strip() or "1")
    except subprocess.TimeoutExpired:
        rc = -1
        row["error"] = f"timeout_after_{c['timeout']}s"
        sh(["docker", "kill", cid])
    wall = time.monotonic() - t0
    row["env_end"] = env_snapshot()
    samp.stop = True
    samp.join(timeout=2)
    logs = sh(["docker", "logs", cid])
    os.makedirs(LOGS, exist_ok=True)
    with open(os.path.join(LOGS, f"{run_id}.log"), "w") as f:
        f.write(logs.stdout)
        f.write("\n----- stderr -----\n")
        f.write(logs.stderr)
    insp = sh(["docker", "inspect", "-f", "{{.State.OOMKilled}} {{.State.ExitCode}}", cid]).stdout.split()
    sh(["docker", "rm", "-f", cid])
    row.update(rc=rc, oom=(insp[0] if insp else None), wall_s=round(wall, 2),
               peak_anon_mib=round(samp.peak_anon / 2**20, 1),
               peak_current_mib=round(samp.peak_current / 2**20, 1),
               mem_samples=samp.samples,
               ts_end=datetime.now(timezone.utc).isoformat(),
               loadavg_end=open("/proc/loadavg").read().split()[:3])
    if rc == 0 and os.path.exists(out_host):
        os.makedirs(RAWD, exist_ok=True)
        shutil.copy2(out_host, os.path.join(RAWD, os.path.basename(out_host)))
        try:
            row["out"] = json.load(open(out_host))
        except ValueError as e:
            row["error"] = f"out_unreadable: {e}"
    elif rc == 0:
        row["error"] = "no_output"
    elif not row.get("error"):
        row["error"] = f"rc={rc}"
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default="", help="comma list of cell ids")
    ap.add_argument("--pairs", default="",
                    help="comma list of cell:rep pairs to run instead of --cells x --reps "
                         "(re-runs of flagged pairs)")
    ap.add_argument("--tag", default=None,
                    help="suffix for run ids and rows (e.g. rerun); tagged rows never count "
                         "as the untagged runs")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--resume", action="store_true",
                    help="skip (cell, arm, rep) already recorded clean")
    a = ap.parse_args()
    if a.pairs:
        plan = [(c, int(r)) for c, r in (x.rsplit(":", 1) for x in a.pairs.split(",") if x)]
    else:
        plan = [(c, r) for c in a.cells.split(",") if c for r in range(1, a.reps + 1)]
    cells = sorted({c for c, _ in plan})
    for x in cells:
        if x not in CELLS:
            sys.exit(f"unknown cell {x}; known: {list(CELLS)}")
    pass_env = env_snapshot()
    profile = pass_env["power_profile"]
    done = done_keys(profile, a.tag) if a.resume else set()
    print(f"[{datetime.now().isoformat(timespec='seconds')}] PASS power_profile={pass_env['power_profile']} "
          f"load1={pass_env['load1']} freq_khz_0_3={pass_env['freq_khz_0_3']} "
          f"containers={pass_env['containers']}", flush=True)
    for cell_id, rep in plan:
        if True:
            for arm in ("pin", "new"):
                if (cell_id, arm, rep) in done:
                    print(f"[skip] {cell_id} {arm} r{rep}", flush=True)
                    continue
                print(f"[{datetime.now().isoformat(timespec='seconds')}] START "
                      f"{cell_id} {arm} r{rep}", flush=True)
                row = run_one(cell_id, arm, rep, profile, a.tag)
                row["tag"] = a.tag
                row["pass_power_profile"] = profile
                row["profile"] = row_profile(row)
                changed = row["profile"] != profile
                with open(ROWS, "a") as f:
                    f.write(json.dumps(row) + "\n")
                print(f"[{datetime.now().isoformat(timespec='seconds')}] END   "
                      f"{cell_id} {arm} r{rep} rc={row.get('rc')} "
                      f"wall={row.get('wall_s')} err={row.get('error')} "
                      f"others={row.get('others_on_cpuset_0_3')} "
                      f"load1={row.get('env_start', {}).get('load1')}->{row.get('env_end', {}).get('load1')} "
                      f"mhz0_3={[f // 1000 for f in row.get('env_end', {}).get('freq_khz_0_3', [])]} "
                      f"profile={row.get('env_end', {}).get('power_profile')}", flush=True)
                if changed:
                    # Coordinator: never compare across profiles; restart the
                    # affected pairs. Stop here so nothing more is measured
                    # under a profile this pass did not start with.
                    print(f"PROFILE CHANGED during the pass: started {profile}, this run "
                          f"{row['profile']} ({row.get('env_start', {}).get('power_profile')} -> "
                          f"{row.get('env_end', {}).get('power_profile')}); stopping. ABORT", flush=True)
                    sys.exit(3)
    print("ALL-DONE", flush=True)


if __name__ == "__main__":
    main()
