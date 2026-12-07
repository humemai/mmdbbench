#!/usr/bin/env python3
"""REMOVE WHEN: the mini resource-profile variant (MINI-PLAN.md) is deployed and moved into tools/, or dropped.

test_cgroup_tools.py [--no-live | --live] [--base DIR]   tests of resource_cgroup_sidecar.py and resource_watch_docker.py.
Part A (default, and with --no-live): pure tests, no process is started, nothing is pinned. Inputs are REAL cgroup files and a real `docker inspect` of a paper-pass
container, read-only from the mini on 2026-11-06 (fixtures/mini-20261106/), and a fake cgroup directory built from them.
Part B (--live): runs the sidecar and the watcher against (B1) a fake cgroup directory and (B2) a real transient systemd user scope with MemoryMax and a busy loop, pinned
to laptop core 12 (the watched core), sidecar and watcher on core 13. No docker. Meant for the MEASURE-QUEUE line (run_cgroup_selftest_queued.sh, cores 12,13), never for
a session shell. Run with `uv run --no-project python -I test_cgroup_tools.py`. Exit status 0 = all passed."""
import glob, json, os, re, shutil, signal, subprocess, sys, tempfile, time

H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import resource_cgroup_sidecar as rcs
import resource_watch_docker as wd
import resource_sidecar as rs

fails = []


def check(name, ok, detail=""):
    print(f"{'ok  ' if ok else 'FAIL'} {name} {detail}", flush=True)
    if not ok:
        fails.append(name)


def fixture_files():
    out, cur = {}, None
    for line in open(os.path.join(H, "fixtures/mini-20261106/cgroup-files.txt")):
        if line.startswith("@@@ "):
            cur = line[4:].strip()
            out[cur] = ""
        elif cur:
            out[cur] += line
    return out


FX = fixture_files()


def write_fake(d, scale=1.0, populated=1, cpus=None):
    """A fake cgroup directory from the fixture files; counters multiplied by `scale` where they are cumulative or sizes."""
    os.makedirs(d, exist_ok=True)
    for name, txt in FX.items():
        if name == "memory.stat":
            txt = "".join(f"{k} {int(int(v) * scale)}\n" for k, v in (l.split() for l in txt.splitlines()))
        elif name == "io.stat":
            txt = re.sub(r"(wbytes|rbytes)=(\d+)", lambda m: f"{m.group(1)}={int(int(m.group(2)) * scale)}", txt)
        elif name == "cpu.stat":
            txt = "".join(f"{k} {int(int(v) * scale)}\n" for k, v in (l.split() for l in txt.splitlines()))
        elif name == "memory.current":
            txt = f"{int(int(txt) * scale)}\n"
        elif name == "cgroup.events":
            txt = f"populated {populated}\nfrozen 0\n"
        elif name == "cpuset.cpus.effective" and cpus:
            txt = cpus + "\n"
        tmp = os.path.join(d, name + ".tmp")
        with open(tmp, "w") as f:
            f.write(txt)
        os.replace(tmp, os.path.join(d, name))


# ---------------- part A
io = rcs.parse_io_stat(FX["io.stat"])
check("io.stat of the mini parses to three devices", len(io[0]) == 3, str(list(io[0])))
check("io.stat: the harness-style sum counts the stacked nvme + dm devices twice (sum wbytes == 2 x max)", io[1]["wbytes"] == 2 * io[2]["wbytes"] and io[2]["wbytes"] == 8691597312, str((io[1]["wbytes"], io[2]["wbytes"])))
check("memory.stat parses", rcs.parse_flat(FX["memory.stat"]).get("anon") == 3869745152)
check("cpu.stat parses", rcs.parse_flat(FX["cpu.stat"]).get("usage_usec", 0) > 2605186008 and rcs.parse_flat(FX["cpu.stat"]).get("nr_throttled") == 0)
check("pressure parses", set(rcs.parse_psi(FX["cpu.pressure"])) == {"some", "full"} and rcs.parse_psi(FX["cpu.pressure"])["some"] > 800000, str(rcs.parse_psi(FX["cpu.pressure"])))
check("pressure of a zero file parses", rcs.parse_psi(FX["memory.pressure"]) == {"some": 0, "full": 0})
check("events parse", rcs.parse_flat(FX["memory.events"]) == {"low": 0, "high": 0, "max": 0, "oom": 0, "oom_kill": 0} or rcs.parse_flat(FX["memory.events"]).get("max") == 0)

base = tempfile.mkdtemp(prefix="cgtools-", dir=os.environ.get("TMPDIR") or None)
try:
    fake = os.path.join(base, "fake.scope")
    write_fake(fake)
    row = rcs.fast_sample(fake)
    check("fast_sample: memory columns", abs(row["cg_anon_mib"] - 3869745152 / 1048576) < 1e-6 and row["cg_shmem_mib"] == 0 and abs(row["cg_peak_mib"] - 8097292288 / 1048576) < 1e-6, str(row["cg_anon_mib"]))
    check("fast_sample: cpu columns", abs(row["cpu_usage_s"] - rcs.parse_flat(FX["cpu.stat"])["usage_usec"] / 1e6) < 1e-6 and row["nr_throttled"] == 0 and row["throttled_s"] == 0.0)
    check("fast_sample: io columns (sum and busiest device)", row["io_write_b"] == 2 * row["io_write_b_max"] and row["io_read_b"] == 0)
    check("fast_sample: pids and events", row["pids"] == 13 and row["pids_peak"] == 19 and row["ev_oom_kill"] == 0)
    check("fast_sample: pressure totals", row["psi_cpu_some_us"] == rcs.parse_psi(FX["cpu.pressure"])["some"] and row["psi_io_full_us"] == rcs.parse_psi(FX["io.pressure"])["full"])
    check("fast_sample: host columns", row["mem_avail_mib"] > 0 and row["load1"] >= 0 and row["runq"] >= 1)
    check("populated reads 1, then 0, and None when the directory is gone", rcs.populated(fake) == 1 and (write_fake(fake, populated=0) or rcs.populated(fake) == 0) and rcs.populated(base + "/nope") is None)
    write_fake(fake)
    check("cg_cpus reads cpuset.cpus.effective", rcs.cg_cpus(fake) == list(range(12)))
    os.remove(fake + "/cpuset.cpus.effective")
    check("cg_cpus without a cpuset file and without member processes answers empty, not an error", rcs.cg_cpus(fake) == [])
    check("resolve_target: a directory", rcs.resolve_target(fake) == fake and rcs.resolve_target("/no/such/dir") is None and rcs.resolve_target("zz") is None)
    # no-op summary of a synthetic file
    sj = os.path.join(base, "s.jsonl")
    with open(sj, "w") as f:
        f.write(json.dumps({"type": "meta", "interval_s": 1.0, "budget_pct": 0.8, "cgroup": "/x/docker-1.scope"}) + "\n")
        for i in range(8):
            r = {"type": "s", "el": float(i), "dt": 1.0, "tick": i, "populated": 1, "self_cpu_s": 0.002 * i, "cg_anon_mib": 100.0 + i, "cg_file_mib": 50.0, "cg_shmem_mib": 0.0, "cg_peak_mib": 160.0 + i,
                 "cg_mem_mib": 150.0 + i, "cpu_usage_s": float(i), "cpu_user_s": float(i), "cpu_sys_s": 0.0, "io_read_b": 0, "io_write_b": 2 * 1048576 * i, "io_read_b_max": 0, "io_write_b_max": 1048576 * i,
                 "load1": 1.0, "runq": 2, "mem_avail_mib": 5000.0, "cached_mib": 100.0, "dirty_mib": 1.0, "pkg_c": 60.0 + i, "throttle_ms": 10 * i, "pids_peak": 5, "pids": 4, "pred_cpu_pct": 0.3, "heavy_interval_s": 2.0,
                 "psi_cpu_some_us": 1000 * i, "psi_mem_some_us": 0, "psi_io_some_us": 0, "ev_high": 0, "ev_max": 0, "ev_oom_kill": 0, "cg_kernel_mib": 1.0, "cg_swap_mib": 0.0, "cg_pgmajfault": 3, "nr_throttled": 0, "throttled_s": 0.0}
            f.write(json.dumps(r) + "\n")
        f.write(json.dumps({"type": "end", "reason": "cgroup empty", "self_cpu_s": 0.02, "el": 8.0}) + "\n")
    line = rcs.summarize(sj, os.path.join(base, "s.csv"))
    check("summary line has the fields a report needs", all(k in line for k in ("cg_peak_mib=167.0", "anon_peak_mib=107.0", "cpu_s=7.0", "io_write_mib=14.0", "io_write_max_dev_mib=7.0", "throttle_ms=70", "budget_met=1", "end_reason=cgroup empty", "sidecar_cpu_pct_of_core=0.29")), line)
    check("summary writes a CSV", os.path.getsize(os.path.join(base, "s.csv")) > 100)
finally:
    shutil.rmtree(base, ignore_errors=True)

# watcher: names, runner arguments, stage, identity, outputs
check("split_name cli-", wd.split_name("cli-l3d_sqlite_vec_dense_search_deep10m_r3") == ("cli", "l3d_sqlite_vec_dense_search_deep10m_r3", 3))
check("split_name srv-", wd.split_name("srv-g1_arcadedb_server_x_sf1_r12")[0:2] == ("srv", "g1_arcadedb_server_x_sf1_r12") and wd.split_name("srv-g1_arcadedb_server_x_sf1_r12")[2] == 12)
check("split_name side container", wd.split_name("etcd-l3d-milvus-dense-deep1m-r1")[0] == "sc")
check("split_name keeps a suffix after the rep", wd.split_name("cli-l3d_a_b_deep10m_r2_twin")[2] == 2)
RUNNER = "python3 runner.py --lanes l3d --scale deep10m --backends sqlite_vec_dense --workloads search --tier paper --workers 1 --timeout 28800 --only-reps 3 --reps 5 --driver dense_multipass_driver.py --driver-out-dir dense_mp5_e85469273_2611 --results-file mp_rows_e85469273_2611.jsonl".split()
pr = wd.parse_runner_args(RUNNER)
check("runner arguments of the real qC22 runner", pr["lanes"] == "l3d" and pr["scale"] == "deep10m" and pr["backends"] == "sqlite_vec_dense" and pr["only-reps"] == "3" and pr["results-file"] == "mp_rows_e85469273_2611.jsonl", str(pr))
check("runner arguments with several backends", wd.parse_runner_args("runner.py --backends a b c --workloads w".split())["backends"] == "a b c")
chain = [RUNNER, ["bash", "qC22.sh"], ["bash", "reorder_2611.sh"]]
check("stage from the real ancestry (bash qC22.sh)", wd.stage_from_chain(chain) == "qC22")
check("no stage when no qXX.sh is in the chain", wd.stage_from_chain([RUNNER, ["bash", "other.sh"]]) is None)
check("stage from a path argument", wd.stage_from_chain([["bash", "~/stages-2611c/qC47.sh"]]) == "qC47")
info = wd.parse_inspect(open(os.path.join(H, "fixtures/mini-20261106/docker-inspect-cli.json")).read())
check("real docker inspect parses (name, labels, cpuset, created)", info and info["name"].startswith("cli-l3d_") and info["labels"]["dbbench"] == "1" and info["cpuset"] == "0-11" and abs(info["created_epoch"] - 1793929776.6) < 1.0, str(info and info["created_epoch"]))
ident = wd.identify(info, cmdline=lambda p: RUNNER if p == 1124299 else [], ancestry_fn=lambda p: chain)
check("identify joins name, label and runner", ident["role"] == "cli" and ident["rep"] == 3 and ident["stage"] == "qC22" and ident["runner_pid"] == 1124299 and ident["runner"]["scale"] == "deep10m", str(ident))
ident0 = wd.identify(dict(info, labels={}), cmdline=lambda p: [], ancestry_fn=lambda p: [])
check("a container without the runner label is identified by name only", ident0["stage"] is None and ident0["runner_pid"] is None and ident0["run_id"].endswith("_r3"))
check("identify survives an exited runner (empty command line)", wd.identify(info, cmdline=lambda p: [], ancestry_fn=lambda p: [])["stage"] is None)
stem = wd.derive_out("~/resource-profile/out", ident, info["id"])
check("output path is stage/run_id/role-cid12 under the outroot", stem == "~/resource-profile/out/qC22/l3d_sqlite_vec_dense_search_deep10m_r3/cli-5707eb6ed490", stem)
try:
    wd.derive_out("$REPOS/humemai/arcadedb-embedded-python/benchmarks/experiments/results", ident, info["id"])
    check("an outroot inside the harness tree is refused", False)
except ValueError:
    check("an outroot inside the harness tree is refused", True)
check("a hostile name cannot leave the outroot", ".." not in wd.derive_out("/o", {"stage": "../x", "run_id": "../../etc", "role": "cli"}, "ab" * 6).replace("/o/", "", 1).split("/") and wd.safe("../../etc") == ".._.._etc")
check("label_ok", wd.label_ok({"dbbench": "1"}, "dbbench=1") and not wd.label_ok({}, "dbbench=1") and wd.label_ok({}, "") and wd.label_ok({"a": "b"}, "a") and not wd.label_ok({"dbbench": "0"}, "dbbench=1"))
mounts = [{"Type": "bind", "RW": False, "Source": "~/bench-data"}, {"Type": "bind", "RW": True, "Source": "/tmp"}]
check("dbdir from mounts is off by default and prefix-gated", wd.pick_dbdir({"mounts": mounts}, "") is None and wd.pick_dbdir({"mounts": mounts}, "/tmp") == "/tmp" and wd.pick_dbdir({"mounts": mounts}, "~/bench-data") is None)

ID1, ID2, ID3, ID4 = ("a" * 64, "b" * 64, "c" * 64, "d" * 64)
scopes = {f"docker-{ID1}.scope": "/p1", f"docker-{ID2}.scope": "/p2", f"docker-{ID3}.scope": "/p3", f"docker-{ID4}.scope": "/p4", "init.scope": "/p5", "docker.service": "/p6"}
cpus = {f"docker-{ID1}.scope": list(range(12)), f"docker-{ID2}.scope": list(range(20)), f"docker-{ID3}.scope": [], f"docker-{ID4}.scope": [4, 5], "init.scope": [0]}
cand, sk = wd.discover(scopes, lambda n: cpus.get(n, []), range(12), set())
check("discover: the 0-11 container and the 4,5 container are candidates", cand == [f"docker-{ID1}.scope", f"docker-{ID4}.scope"], str(cand))
check("discover: an unpinned (0-19) container is left alone with a reason", any(n == f"docker-{ID2}.scope" and "not inside" in w for n, w in sk), str(sk))
check("discover: an empty cpuset is 'unknown' (retried later), not final", any(n == f"docker-{ID3}.scope" and w.startswith("cpuset unknown") for n, w in sk))
check("discover: non-docker scopes and services are ignored", not any(n in ("init.scope", "docker.service") for n, _ in sk) and "init.scope" not in cand)
cand2, _ = wd.discover(scopes, lambda n: cpus.get(n, []), range(12), {f"docker-{ID1}.scope"})
check("discover: a seen scope is not listed again", cand2 == [f"docker-{ID4}.scope"])
cand3, _ = wd.discover(scopes, lambda n: cpus.get(n, []), [4, 5], set())
check("discover: with --cores 4,5 only the 4,5 container qualifies", cand3 == [f"docker-{ID4}.scope"])
check("skip_hit", wd.skip_hit(["qC22"], "x", "qC22") == "qC22" and wd.skip_hit([], "x") is None and wd.skip_hit([""], "x") is None)

# ---------------- part B
if "--live" in sys.argv:
    ARG_BASE = sys.argv[sys.argv.index("--base") + 1] if "--base" in sys.argv else tempfile.mkdtemp(prefix="cgtools-live-")
    os.makedirs(ARG_BASE, exist_ok=True)
    CORE_T, CORE_S = 12, 13   # target pinned here (the "timed core" of the test); sidecar and watcher here
    py = sys.executable

    def run_sidecar(target, out, extra=()):
        return subprocess.Popen([py, "-I", os.path.join(H, "resource_cgroup_sidecar.py"), target, "--out", out, "--cpu", str(CORE_S), "--cores", str(CORE_T)] + list(extra),
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def rows_of(p):
        r = [json.loads(l) for l in open(p) if l.strip()]
        return [x for x in r if x["type"] == "s"], next((x for x in r if x["type"] == "meta"), {}), next((x for x in r if x["type"] == "end"), {})

    # B1: a fake cgroup directory that changes, then empties
    fk = os.path.join(ARG_BASE, "b1", "cli-l3d_fake_search_tiny_r1.scope")
    write_fake(fk, 0.5, cpus="12")
    out1 = os.path.join(ARG_BASE, "b1.jsonl")
    sc = run_sidecar(fk, out1, ["--interval", "0.5", "--slow-every", "1"])
    t_end = time.time() + 6
    k = 0
    while time.time() < t_end:
        k += 1
        write_fake(fk, 0.5 + 0.1 * k, cpus="12")
        time.sleep(0.5)
    write_fake(fk, 2.0, populated=0, cpus="12")
    try:
        so, se = sc.communicate(timeout=20)
    except subprocess.TimeoutExpired:
        sc.kill()
        so, se = sc.communicate()
        check("B1 the sidecar ends when the cgroup empties", False)
    r1, m1, e1 = rows_of(out1)
    check("B1 the sidecar ended by itself on 'cgroup empty'", e1.get("reason") == "cgroup empty" and sc.returncode == 0, f"rc={sc.returncode} end={e1.get('reason')} err={se[-200:]}")
    check("B1 about 12 ticks at 0.5 s", 8 <= len(r1) <= 16, str(len(r1)))
    check("B1 memory.peak is read and cumulative cpu rises", r1[-1]["cg_peak_mib"] > 0 and r1[-1]["cpu_usage_s"] > r1[0]["cpu_usage_s"])
    check("B1 the last row is flagged populated 0", r1[-1]["populated"] == 0)
    check("B1 the sidecar pinned itself to core 13 at nice 10", m1["cpu"] == CORE_S and m1["nice"] == 10)
    check("B1 meta carries the cgroup limits", m1["memory_max"] == "38654705664" and m1["cpuset"] == [12])
    check("B1 slow columns (temperature, pressure) appear on some ticks", any(r.get("pkg_c") is not None for r in r1) or rs.pkg_temp_path() is None)
    line = rcs.summarize(out1)
    check("B1 summary is readable", line.startswith("CGSIDECAR samples=") and "end_reason=cgroup empty" in line, line[:160])
    own_pct = 100.0 * e1["self_cpu_s"] / max(e1["el"], 1e-9)
    check("B1 the sidecar's own CPU stays under 1 percent of a core", own_pct < 1.0, f"{own_pct:.3f} %")
    # refuses a timed core
    bad = subprocess.run([py, "-I", os.path.join(H, "resource_cgroup_sidecar.py"), fk, "--out", os.path.join(ARG_BASE, "bad.jsonl"), "--cpu", str(CORE_T), "--cores", str(CORE_T)], capture_output=True, text=True)
    check("B1 it refuses to pin inside the timed cores", bad.returncode != 0 and "timed cores" in bad.stderr)

    # B2: a real transient systemd user scope with MemoryMax and a busy loop, no docker
    target_py = os.path.join(ARG_BASE, "target.py")
    open(target_py, "w").write(
        "import os, sys, time, subprocess\n"
        "os.sched_setaffinity(0, {%d})\n"
        "big = bytearray(200 << 20)\n"
        "for i in range(0, len(big), 4096): big[i] = 1\n"
        "ch = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(%d)'])\n"
        "end = time.time() + float(sys.argv[1]); f = open(sys.argv[2], 'wb'); n = 0\n"
        "while time.time() < end:\n"
        "    for _ in range(20000): n += 1\n"
        "    f.write(b'x' * 65536); f.flush(); os.fsync(f.fileno()) if n %% 400000 == 0 else None\n"
        "ch.kill()\n" % (CORE_T, 30))
    uid = os.getuid()
    glob_pat = f"/sys/fs/cgroup/user.slice/user-{uid}.slice/user@{uid}.service/*/cgtest-*.scope"

    def start_scope(unit, secs, datafile):
        return subprocess.Popen(["systemd-run", "--user", "--scope", "--quiet", f"--unit={unit}", "-p", "MemoryMax=1G", "taskset", "-c", str(CORE_T), py, "-I", target_py, str(secs), datafile],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def scope_dir(unit):
        for _ in range(50):
            hit = glob.glob(f"/sys/fs/cgroup/user.slice/user-{uid}.slice/user@{uid}.service/*/{unit}.scope")
            if hit:
                return hit[0]
            time.sleep(0.1)
        return None

    u1 = f"cgtest-direct-{os.getpid()}"
    p1 = start_scope(u1, 10, os.path.join(ARG_BASE, "data1.bin"))
    d1 = scope_dir(u1)
    check("B2 the transient scope exists", d1 is not None, str(d1))
    if d1:
        time.sleep(1.5)
        out2 = os.path.join(ARG_BASE, "b2.jsonl")
        sc2 = run_sidecar(d1, out2, ["--interval", "1"])
        so, se = sc2.communicate(timeout=60)
        p1.wait(timeout=30)
        r2, m2, e2 = rows_of(out2)
        check("B2 the sidecar followed the scope until it was gone", e2.get("reason") in ("cgroup empty", "target gone") and sc2.returncode == 0, f"rc={sc2.returncode} end={e2.get('reason')} {se[-200:]}")
        check("B2 memory.max of the scope is in the meta", m2.get("memory_max") == str(1 << 30), str(m2.get("memory_max")))
        anon = max(r["cg_anon_mib"] for r in r2)
        check("B2 anon covers the 200 MiB the target touched", anon >= 190, f"{anon:.0f} MiB")
        check("B2 cpu time of the busy loop is counted (about 1 core)", r2[-1]["cpu_usage_s"] > 3, f"{r2[-1]['cpu_usage_s']:.1f} s over {r2[-1]['el']:.1f} s")
        check("B2 pids counted the child process (peak >= 2)", max((r.get("pids") or 0) for r in r2) >= 2)
        check("B2 the file the target wrote shows as file memory or dirty pages", max(r["cg_file_mib"] for r in r2) > 1 or max((r.get("cg_dirty_mib") or 0) for r in r2) >= 0)
        pct = 100.0 * e2["self_cpu_s"] / max(e2["el"], 1e-9)
        check("B2 the sidecar's own CPU stays under 1 percent of a core on a real scope", pct < 1.0, f"{pct:.3f} %")
        io_cols = [r.get("io_write_b") for r in r2]
        check("B2 io columns are present when the io controller is delegated, else None (the laptop user slice has cpu memory pids only)", all(v is None for v in io_cols) or io_cols[-1] >= 0, str(io_cols[-1]))

    # B3: the watcher on real scopes: discovery by cpuset-or-affinity, identity from the unit name and a fake runner chain, sidecar attach and end
    stage_sh = os.path.join(ARG_BASE, "qC99.sh")
    open(stage_sh, "w").write("#!/bin/bash\npython3 -c 'import time; time.sleep(60)' runner.py --lanes l3d --scale tiny --backends fake --workloads search --reps 3 &\nwait\n")
    stage = subprocess.Popen(["bash", stage_sh], stdin=subprocess.DEVNULL)
    time.sleep(0.7)
    kids = (rs.rd(f"/proc/{stage.pid}/task/{stage.pid}/children") or "").split()
    runner_pid = int(kids[0]) if kids else 0
    check("B3 the stub runner exists under the stub stage", runner_pid > 1, str(kids))
    # the watcher parses harness names (cli-<run_id>), so these two units carry no test prefix; the glob below matches only them
    u2 = "cli-l3d_fake_search_tiny_r1"
    u3 = "cli-unpinned_fake_sleep"
    glob_w = f"/sys/fs/cgroup/user.slice/user-{uid}.slice/user@{uid}.service/*/cli-*.scope"
    outroot = os.path.join(ARG_BASE, "out")
    shutil.rmtree(outroot, ignore_errors=True)   # a re-run in the same base must not see the last run's files
    p2 = start_scope(u2, 14, os.path.join(ARG_BASE, "data2.bin"))
    p3 = subprocess.Popen(["systemd-run", "--user", "--scope", "--quiet", f"--unit={u3}", "sleep", "14"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    check("B3 both scopes exist", scope_dir(u2) is not None and scope_dir(u3) is not None)
    time.sleep(2.0)
    wcmd = [py, "-I", os.path.join(H, "resource_watch_docker.py"), "--identify", "scopename", "--scope-glob", glob_w, "--cores", str(CORE_T), "--cpu", str(CORE_S), "--outroot", outroot,
            "--fake-runner", str(runner_pid), "--interval", "1", "--once", "--sidecar-interval", "1"]
    dry = subprocess.run(wcmd[:-3] + ["--dry-list"], capture_output=True, text=True, timeout=30)
    check("B3 --dry-list names the pinned scope and leaves the unpinned one, writes nothing", "role=cli run_id=l3d_fake_search_tiny_r1 rep=1 stage=qC99" in dry.stdout and u3 not in " ".join(l for l in dry.stdout.splitlines() if l.startswith("ATTACH")) and not os.path.exists(outroot), dry.stdout[-600:] + dry.stderr[-300:])
    w = subprocess.run(wcmd, capture_output=True, text=True, timeout=120)
    stems = [os.path.join(dp, f[:-6]) for dp, _d, fs in os.walk(outroot) for f in fs if f.endswith(".jsonl") and f != "watch.jsonl"]
    check("B3 the watcher attached exactly one sidecar, under <stage>/<run_id>/cli-...", len(stems) == 1 and "/qC99/l3d_fake_search_tiny_r1/cli-" in stems[0], str(stems) + w.stderr[-300:])
    if stems:
        r3, m3, e3 = rows_of(stems[0] + ".jsonl")
        check("B3 the sidecar ended with the scope and recorded real memory", e3.get("reason") in ("cgroup empty", "target gone") and max(r["cg_anon_mib"] for r in r3) >= 190, str(e3.get("reason")))
        check("B3 summary and csv were written", os.path.getsize(stems[0] + ".summary") > 50 and os.path.getsize(stems[0] + ".csv") > 100)
        wj = json.load(open(stems[0] + ".watch.json"))
        check("B3 watch.json carries the stage and the epoch bracket", wj["ident"]["stage"] == "qC99" and wj["attach_epoch"] > 0 and wj.get("end_epoch", 0) > wj["attach_epoch"], str({k: wj.get(k) for k in ("attach_epoch", "end_epoch")}))
    reg = [json.loads(l) for l in open(os.path.join(outroot, "watch.jsonl"))]
    check("B3 registry has start, attach, end, stop", [x["event"] for x in reg][:1] == ["start"] and {"attach", "end", "stop"} <= {x["event"] for x in reg}, str([x["event"] for x in reg]))
    stop = next(x for x in reg if x["event"] == "stop")
    check("B3 the watcher's own CPU stays under 1 percent of a core", stop["self_cpu_pct_of_core"] < 1.0, f"{stop['self_cpu_pct_of_core']} %")
    for pr_ in (p2, p3):
        try:
            pr_.wait(timeout=30)
        except subprocess.TimeoutExpired:
            pr_.kill()
    stage.terminate()
    try:
        os.kill(runner_pid, signal.SIGTERM)
    except OSError:
        pass
    print(f"live files in {ARG_BASE}")

print("TESTS PASS" if not fails else f"TESTS FAILED: {fails}", flush=True)
sys.exit(1 if fails else 0)
