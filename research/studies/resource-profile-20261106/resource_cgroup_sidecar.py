#!/usr/bin/env python3
"""REMOVE WHEN: the mini resource-profile variant (MINI-PLAN.md) is deployed and moved into tools/, or dropped.

resource_cgroup_sidecar.py TARGET --out FILE.jsonl [options]   sample one cgroup v2 (a docker container's scope) from OUTSIDE, once per interval.
resource_cgroup_sidecar.py --summarize FILE.jsonl [--csv OUT.csv]   one-line summary (and an optional CSV) of a sample file.

TARGET is a cgroup directory (/sys/fs/cgroup/system.slice/docker-<id>.scope), a docker container id (12 to 64 hex digits, resolved to that scope), or a
pid (its own cgroup). This is the mini variant of resource_sidecar.py (which samples a process TREE from /proc and needs to read /proc/PID/io, smaps_rollup
and environ: all root-only for a container's processes on the mini). It reads only files the user `tk` can read there (checked read-only 2026-11-06):
  memory.current memory.peak memory.stat memory.swap.current memory.events memory.pressure cpu.stat cpu.pressure io.stat io.pressure pids.current pids.peak
  pids.events cpuset.cpus.effective cgroup.events cgroup.procs  (+ /proc/loadavg /proc/meminfo /proc/pressure/* and the thermal files of the sidecar's own host)
It never writes a cgroup file (memory.peak is never reset), sends no signal, runs no program inside the target and never calls docker.

Same shape as resource_sidecar.py (one JSON object per line: meta, ticks, end; same self-tuning contract: own CPU, start-up included, under --budget-pct of
one core on average, default 0.8) and the SAME COLUMN NAMES where a column means the same thing, so one reader serves both:
  cg_mem_mib cg_peak_mib cg_anon_mib cg_file_mib cg_shmem_mib       memory.current, memory.peak (read, never reset), memory.stat anon / file / shmem
  cg_kernel_mib cg_mapped_mib cg_dirty_mib cg_writeback_mib         memory.stat kernel, file_mapped, file_dirty, file_writeback
  cg_swap_mib cg_pgfault cg_pgmajfault                              memory.swap.current, cumulative page faults and major faults
  cpu_usage_s cpu_user_s cpu_sys_s nr_throttled throttled_s         cpu.stat (cumulative since the cgroup was made, so a late attach loses nothing)
  io_read_b io_write_b io_read_ios io_write_ios                     io.stat summed over devices, the SAME definition as the DBBench harness (runner.read_io_stat)
  io_read_b_max io_write_b_max                                      io.stat of the single busiest device. Stacked block devices (nvme0n1 and the LVM dm-0 on it) each list the same
                                                                    bytes in io.stat, so the sum can count one write twice; the max is the other bound (the end row lists every device)
  pids pids_peak                                                    pids.current, pids.peak
  ev_high ev_max ev_oom ev_oom_kill                                 memory.events (cumulative counts)
  psi_cpu_some_us psi_cpu_full_us psi_mem_some_us psi_mem_full_us psi_io_some_us psi_io_full_us   cgroup pressure totals (cumulative microseconds)
  sys_psi_cpu_some_us sys_psi_mem_some_us sys_psi_mem_full_us sys_psi_io_some_us sys_psi_io_full_us   /proc/pressure totals (slow class)
  mem_avail_mib cached_mib dirty_mib swap_used_mib load1 runq       /proc/meminfo, /proc/loadavg of the host
  disk_apparent_mib disk_alloc_mib disk_files                       the --dbdir walk (only when a host-readable data directory is given: on the mini the
                                                                    databases live inside the container (writable layer or volume under root-only /var/lib/docker), so this is normally absent)
  pkg_c throttle_ms freq_khz                                        package temperature, summed core_throttle_total_time_ms and mean scaling_cur_freq of --thermal-cpus (default: the cgroup's cpuset)
  t el dt tick populated self_cpu_s heavy_interval_s heavy_cost_ms cheap_cost_ms pred_cpu_pct

Self-tuning: the fast class (the cgroup files, loadavg, meminfo) runs every tick and costs about 0.3 ms; the slow class (thermal and frequency of up to 20 cpus, the
system pressure files, the optional --dbdir walk) runs every --slow-every seconds. Both are timed with thread CPU time. The tick interval is stretched if the fast class alone
would exceed 60 percent of the budget, the slow interval so that start-up + fast + slow stays under --budget-pct (cap --heavy-max). The interval in force is a column on every
tick; the summary says whether the budget was met.

Placement: it pins ITSELF to --cpu (default 19, an E-core outside the paper pass's cpuset 0-11) and renices itself to 10, and refuses every core in --cores (default 0-11, the
timed cores of the mini) unless --force. Standard library only: runs under `python3 -I` (the mini has no uv).
"""
import argparse, json, os, re, statistics, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import resource_sidecar as rs   # our own file: rd, kv_kb, parse_cpulist, walk_size, pkg_temp_path, cgroup_dir (not modified)

MIB = 1048576.0
CG_ROOT = "/sys/fs/cgroup"
STAT_KEYS = {"anon": "cg_anon_mib", "file": "cg_file_mib", "shmem": "cg_shmem_mib", "kernel": "cg_kernel_mib", "file_mapped": "cg_mapped_mib",
             "file_dirty": "cg_dirty_mib", "file_writeback": "cg_writeback_mib"}


def resolve_target(t):
    """cgroup directory of TARGET (dir, docker id, or pid); None when it cannot be found."""
    if os.path.isdir(t):
        return t.rstrip("/")
    if re.fullmatch(r"[0-9a-f]{12,64}", t):
        for d in (f"{CG_ROOT}/system.slice/docker-{t}.scope",):
            if os.path.isdir(d):
                return d
        try:
            for n in os.listdir(f"{CG_ROOT}/system.slice"):
                if n.startswith(f"docker-{t}") and n.endswith(".scope"):
                    return f"{CG_ROOT}/system.slice/{n}"
        except OSError:
            pass
        return None
    if t.isdigit():
        return rs.cgroup_dir(int(t))
    return None


def parse_flat(text):
    """`key value` lines (memory.stat, cpu.stat, memory.events, pids.events, cgroup.events) -> {key: int}."""
    out = {}
    for line in (text or "").splitlines():
        p = line.split()
        if len(p) == 2:
            try:
                out[p[0]] = int(p[1])
            except ValueError:
                pass
    return out


def parse_io_stat(text):
    """io.stat -> ({dev: {rbytes, wbytes, rios, wios}}, sum dict) ; the sum is what runner.read_io_stat reports."""
    devs = {}
    for line in (text or "").splitlines():
        p = line.split()
        if len(p) < 2:
            continue
        d = {}
        for tok in p[1:]:
            k, _, v = tok.partition("=")
            if k in ("rbytes", "wbytes", "rios", "wios") and v.isdigit():
                d[k] = int(v)
        devs[p[0]] = d
    tot = {k: sum(d.get(k, 0) for d in devs.values()) for k in ("rbytes", "wbytes", "rios", "wios")}
    mx = {k: max([d.get(k, 0) for d in devs.values()] or [0]) for k in ("rbytes", "wbytes")}
    return devs, tot, mx


def parse_psi(text):
    """pressure file -> {'some': total_us, 'full': total_us} (missing lines absent)."""
    out = {}
    for line in (text or "").splitlines():
        p = line.split()
        if p and p[0] in ("some", "full"):
            for tok in p[1:]:
                if tok.startswith("total="):
                    out[p[0]] = int(tok[6:])
    return out


def dev_names(devs):
    out = {}
    for d in devs:
        try:
            out[d] = os.path.basename(os.readlink(f"/sys/dev/block/{d}"))
        except OSError:
            out[d] = None
    return out


def cg_cpus(cg):
    """cpus of a cgroup: cpuset.cpus.effective, else the union of its processes' Cpus_allowed_list (cpuset not enabled there). Empty list when unknown."""
    txt = rs.rd(cg + "/cpuset.cpus.effective")
    if txt is not None and txt.strip():
        return rs.parse_cpulist(txt)
    cpus = set()
    for pid in (rs.rd(cg + "/cgroup.procs") or "").split():
        for line in (rs.rd(f"/proc/{pid}/status") or "").splitlines():
            if line.startswith("Cpus_allowed_list"):
                cpus |= set(rs.parse_cpulist(line.split(":", 1)[1]))
    return sorted(cpus)


def fast_sample(cg):
    """One tick of the cgroup files: a dict of columns (None where a file or controller is missing)."""
    row = {}
    cur = (rs.rd(cg + "/memory.current") or "").strip()
    pk = (rs.rd(cg + "/memory.peak") or "").strip()
    row["cg_mem_mib"] = int(cur) / MIB if cur.isdigit() else None
    row["cg_peak_mib"] = int(pk) / MIB if pk.isdigit() else None
    ms = parse_flat(rs.rd(cg + "/memory.stat"))
    for k, name in STAT_KEYS.items():
        row[name] = ms[k] / MIB if k in ms else None
    row["cg_pgfault"] = ms.get("pgfault")
    row["cg_pgmajfault"] = ms.get("pgmajfault")
    sw = (rs.rd(cg + "/memory.swap.current") or "").strip()
    row["cg_swap_mib"] = int(sw) / MIB if sw.isdigit() else None
    cs = parse_flat(rs.rd(cg + "/cpu.stat"))
    row["cpu_usage_s"] = cs["usage_usec"] / 1e6 if "usage_usec" in cs else None
    row["cpu_user_s"] = cs["user_usec"] / 1e6 if "user_usec" in cs else None
    row["cpu_sys_s"] = cs["system_usec"] / 1e6 if "system_usec" in cs else None
    row["nr_throttled"] = cs.get("nr_throttled")
    row["throttled_s"] = cs["throttled_usec"] / 1e6 if "throttled_usec" in cs else None
    io = rs.rd(cg + "/io.stat")
    if io is None:
        for k in ("io_read_b", "io_write_b", "io_read_ios", "io_write_ios", "io_read_b_max", "io_write_b_max"):
            row[k] = None
    else:
        _d, tot, mx = parse_io_stat(io)
        row.update(io_read_b=tot["rbytes"], io_write_b=tot["wbytes"], io_read_ios=tot["rios"], io_write_ios=tot["wios"], io_read_b_max=mx["rbytes"], io_write_b_max=mx["wbytes"])
    pc = (rs.rd(cg + "/pids.current") or "").strip()
    pp = (rs.rd(cg + "/pids.peak") or "").strip()
    row["pids"] = int(pc) if pc.isdigit() else None
    row["pids_peak"] = int(pp) if pp.isdigit() else None
    ev = parse_flat(rs.rd(cg + "/memory.events"))
    for k in ("high", "max", "oom", "oom_kill"):
        row["ev_" + k] = ev.get(k)
    for fname, tag in (("cpu.pressure", "cpu"), ("memory.pressure", "mem"), ("io.pressure", "io")):
        p = parse_psi(rs.rd(f"{cg}/{fname}"))
        row[f"psi_{tag}_some_us"] = p.get("some")
        row[f"psi_{tag}_full_us"] = p.get("full")
    mi = rs.kv_kb(rs.rd("/proc/meminfo"))
    row["mem_avail_mib"] = mi.get("MemAvailable", 0) / 1024.0
    row["cached_mib"] = mi.get("Cached", 0) / 1024.0
    row["dirty_mib"] = mi.get("Dirty", 0) / 1024.0
    row["swap_used_mib"] = (mi.get("SwapTotal", 0) - mi.get("SwapFree", 0)) / 1024.0
    la = (rs.rd("/proc/loadavg") or "0 0 0 0/0").split()
    row["load1"] = float(la[0])
    row["runq"] = int(la[3].split("/")[0])
    return row


def populated(cg):
    """cgroup.events `populated`: 1 while a process lives in it; None when the file is gone (the cgroup was removed)."""
    txt = rs.rd(cg + "/cgroup.events")
    if txt is None:
        return None
    return parse_flat(txt).get("populated", 1)


def run(a):
    cores = set(rs.parse_cpulist(a.cores))
    if a.cpu in cores and not a.force:
        sys.exit(f"resource_cgroup_sidecar: core {a.cpu} is one of the timed cores {a.cores}; pass another --cpu or --force")
    try:
        os.sched_setaffinity(0, {a.cpu})
    except OSError as e:
        sys.exit(f"resource_cgroup_sidecar: cannot pin to core {a.cpu}: {e}")
    try:
        os.setpriority(os.PRIO_PROCESS, 0, 10)
    except OSError:
        pass
    cg = resolve_target(a.target)
    if not cg or populated(cg) is None:
        sys.exit(f"resource_cgroup_sidecar: no cgroup for {a.target}")
    ptemp = rs.pkg_temp_path()
    cpus = cg_cpus(cg)
    tcpus = rs.parse_cpulist(a.thermal_cpus) if a.thermal_cpus else (cpus if 0 < len(cpus) < (os.cpu_count() or 99) else [])
    budget = a.budget_pct / 100.0
    cap = a.heavy_max
    base_tick, base_slow = a.interval, a.slow_every
    ivl = {"tick": base_tick, "slow": base_slow}
    cost = {"fast": None, "slow": None}
    ALPHA = 0.6
    GRACE = 0.025
    thread_time = time.thread_time
    devs0, _t, _m = parse_io_stat(rs.rd(cg + "/io.stat"))
    out = open(a.out, "w", buffering=1)
    procs = (rs.rd(cg + "/cgroup.procs") or "").split()
    meta = {"type": "meta", "mode": "cgroup", "t": time.time(), "cgroup": cg, "target": a.target, "sidecar_pid": os.getpid(), "interval_s": base_tick, "slow_every_s": base_slow,
            "budget_pct": a.budget_pct, "heavy_max_s": cap, "cpu": a.cpu, "nice": 10, "cores_forbidden": sorted(cores), "dbdir": a.dbdir, "kernel": os.uname().release, "host": os.uname().nodename,
            "cpuset": cpus, "thermal_cpus": tcpus, "first_proc_cmdline": (rs.rd(f"/proc/{procs[0]}/cmdline") or "").replace("\0", " ").strip()[:300] if procs else None,
            "memory_max": (rs.rd(cg + "/memory.max") or "").strip(), "memory_high": (rs.rd(cg + "/memory.high") or "").strip(), "cpu_max": (rs.rd(cg + "/cpu.max") or "").strip(),
            "pids_max": (rs.rd(cg + "/pids.max") or "").strip(), "io_devices": dev_names(devs0), "files": sorted(n for n in os.listdir(cg) if "." in n and not os.path.isdir(os.path.join(cg, n)))[:80]}
    out.write(json.dumps(meta) + "\n")
    stopping = {"flag": False}
    import signal
    signal.signal(signal.SIGTERM, lambda *_: stopping.update(flag=True))
    signal.signal(signal.SIGINT, lambda *_: stopping.update(flag=True))
    t_start = time.monotonic()
    t0 = t_start
    t_prev = t_start
    tick = 0
    next_tick = t_start
    due_slow = t_start
    last_slow = None
    slow_cum = 0.0
    pred = None
    slow_vals = {"pkg_c": None, "throttle_ms": None, "freq_khz": None, "disk_apparent_mib": None, "disk_alloc_mib": None, "disk_files": None,
                 "sys_psi_cpu_some_us": None, "sys_psi_mem_some_us": None, "sys_psi_mem_full_us": None, "sys_psi_io_some_us": None, "sys_psi_io_full_us": None}
    disk = (None, None, None)
    reason = "target gone"
    last_io_devs = devs0
    while not stopping["flag"]:
        now = time.monotonic()
        ct0 = thread_time()
        pop = populated(cg)
        if pop is None:
            break
        run_slow = now >= due_slow - 0.5 * base_tick
        if run_slow and budget > 0 and cost["slow"] is not None and cost["slow"] > 0.002 and last_slow is not None and now - last_slow < cap \
                and time.process_time() + cost["slow"] > budget * (now - t0) + GRACE:
            run_slow = False   # credit gate: a slow read that the budget has not paid for yet waits (the first read and the cap always run)
        row = {"type": "s", "t": time.time(), "el": round(now - t0, 3), "dt": round(now - t_prev, 3), "tick": tick, "populated": pop}
        t_prev = now
        row.update(fast_sample(cg))
        cheap_now = thread_time() - ct0
        spent_slow = 0.0
        if run_slow:
            c0 = thread_time()
            if a.dbdir:
                disk = tuple(x / MIB if i < 2 else x for i, x in enumerate(rs.walk_size(a.dbdir)))
            slow_vals["disk_apparent_mib"], slow_vals["disk_alloc_mib"], slow_vals["disk_files"] = disk
            slow_vals["pkg_c"] = int((rs.rd(ptemp) or "0").strip()) / 1000.0 if ptemp else None
            slow_vals["throttle_ms"] = sum(int((rs.rd(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_total_time_ms") or "0").strip() or 0) for c in tcpus) if tcpus else None
            fr = [int((rs.rd(f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_cur_freq") or "0").strip() or 0) for c in tcpus]
            slow_vals["freq_khz"] = statistics.mean(fr) if fr and any(fr) else None
            for fname, tag in (("cpu", "cpu"), ("memory", "mem"), ("io", "io")):
                p = parse_psi(rs.rd(f"/proc/pressure/{fname}"))
                if tag == "cpu":
                    slow_vals["sys_psi_cpu_some_us"] = p.get("some")
                else:
                    slow_vals[f"sys_psi_{tag}_some_us"] = p.get("some")
                    slow_vals[f"sys_psi_{tag}_full_us"] = p.get("full")
            spent_slow = thread_time() - c0
            last_slow = now
            slow_cum += spent_slow
            cost["slow"] = spent_slow if cost["slow"] is None else ALPHA * spent_slow + (1 - ALPHA) * cost["slow"]
            due_slow = max(due_slow + ivl["slow"], now)
            row.update(slow_vals)
        else:
            row.update({k: None for k in slow_vals})
        ts = os.times()
        row["self_cpu_s"] = ts.user + ts.system + ts.children_user + ts.children_system
        cost["fast"] = cheap_now if cost["fast"] is None else ALPHA * cheap_now + (1 - ALPHA) * cost["fast"]
        if budget > 0:   # self-tuning
            startup_rate = max(time.process_time() - slow_cum - tick * (cost["fast"] or 0.0), 0.0) / max(time.monotonic() - t0, 30.0)
            ivl["tick"] = base_tick if cost["fast"] / base_tick <= 0.6 * budget else min(cap, cost["fast"] / (0.6 * budget))
            left = budget - startup_rate - cost["fast"] / ivl["tick"]
            c = cost["slow"] or 0.0
            ivl["slow"] = base_slow if (c / base_slow <= left) else (min(cap, c / left) if left > 0 else cap)
        pred = 100.0 * (max(time.process_time() - slow_cum - tick * (cost["fast"] or 0.0), 0.0) / max(time.monotonic() - t0, 30.0) + cost["fast"] / ivl["tick"] + (cost["slow"] or 0.0) / ivl["slow"])
        row["heavy_interval_s"] = round(ivl["slow"], 3)
        row["heavy_cost_ms"] = round(1000.0 * spent_slow, 3)
        row["cheap_cost_ms"] = round(1000.0 * cheap_now, 3)
        row["pred_cpu_pct"] = round(pred, 3)
        out.write(json.dumps(row, separators=(",", ":")) + "\n")
        tick += 1
        if pop == 0:   # the last process left: one final row is written, then stop
            break
        next_tick += ivl["tick"]
        dly = next_tick - time.monotonic()
        if dly > 0:
            time.sleep(dly)
        else:
            next_tick = time.monotonic()   # fell behind: do not try to catch up
    if stopping["flag"]:
        reason = "signal"
    elif populated(cg) == 0:
        reason = "cgroup empty"
    devs_end, tot_end, _mx = parse_io_stat(rs.rd(cg + "/io.stat"))
    end = {"type": "end", "t": time.time(), "el": round(time.monotonic() - t0, 3), "ticks": tick, "reason": reason, "io_devices": devs_end or last_io_devs}
    if a.dbdir:
        w = rs.walk_size(a.dbdir)
        end.update(disk_final_apparent_mib=w[0] / MIB, disk_final_alloc_mib=w[1] / MIB, disk_final_files=w[2])
    ts = os.times()
    end["self_cpu_s"] = ts.user + ts.system + ts.children_user + ts.children_system
    end.update(heavy_interval_target_s={k: round(v, 3) for k, v in ivl.items()}, pred_cpu_pct=pred,
               cost_ms={k: (None if v is None else round(1000.0 * v, 3)) for k, v in cost.items()})
    out.write(json.dumps(end) + "\n")
    out.close()


def summarize(path, csv_out=None):
    rows, meta, end = [], {}, {}
    for l in open(path):
        if not l.strip():
            continue
        r = json.loads(l)
        if r["type"] == "meta":
            meta = r
        elif r["type"] == "end":
            end = r
        else:
            rows.append(r)
    if not rows:
        return "CGSIDECAR samples=0"

    def col(k):
        return [r[k] for r in rows if r.get(k) is not None]

    def mx(k):
        v = col(k)
        return max(v) if v else None

    def settled(k):   # median of the last 5 ticks that still had a process
        v = [r[k] for r in rows if r.get(k) is not None and r.get("populated", 1)][-5:]
        return statistics.median(v) if v else None

    def last(k):
        v = col(k)
        return v[-1] if v else None

    def delta(k):
        v = col(k)
        return (v[-1] - v[0]) if v else None

    def f(x, nd=1):
        return "NA" if x is None else f"{x:.{nd}f}"

    dur = rows[-1]["el"] or 1e-9
    cpu = last("cpu_usage_s")
    thr = col("throttle_ms")
    dts = [r["dt"] for r in rows[1:]]
    hi = col("heavy_interval_s")
    pc = col("pred_cpu_pct")
    budget = meta.get("budget_pct")
    parts = [("samples", str(len(rows))), ("dur_s", f(dur)), ("interval_s", str(meta.get("interval_s"))), ("cgroup", os.path.basename(meta.get("cgroup", "") or "NA")),
             ("cg_peak_mib", f(mx("cg_peak_mib"))), ("cg_mem_max_mib", f(mx("cg_mem_mib"))),
             ("anon_peak_mib", f(mx("cg_anon_mib"))), ("file_peak_mib", f(mx("cg_file_mib"))), ("shmem_peak_mib", f(mx("cg_shmem_mib"))), ("kernel_peak_mib", f(mx("cg_kernel_mib"))),
             ("anon_settled_mib", f(settled("cg_anon_mib"))), ("file_settled_mib", f(settled("cg_file_mib"))), ("shmem_settled_mib", f(settled("cg_shmem_mib"))),
             ("owned_peak_mib", f(max([r["cg_anon_mib"] + (r["cg_shmem_mib"] or 0) for r in rows if r.get("cg_anon_mib") is not None] or [None]) if col("cg_anon_mib") else None)),
             ("swap_max_mib", f(mx("cg_swap_mib"))), ("pgmajfault", str(last("cg_pgmajfault") if last("cg_pgmajfault") is not None else "NA")),
             ("cpu_s", f(cpu)), ("cpu_user_s", f(last("cpu_user_s"))), ("cpu_sys_s", f(last("cpu_sys_s"))), ("cpu_cores_mean", f(cpu / dur if cpu is not None else None, 2)),
             ("nr_throttled", str(last("nr_throttled") if last("nr_throttled") is not None else "NA")), ("throttled_s", f(last("throttled_s"), 2)),
             ("io_read_mib", f(last("io_read_b") / MIB if last("io_read_b") is not None else None)), ("io_write_mib", f(last("io_write_b") / MIB if last("io_write_b") is not None else None)),
             ("io_read_max_dev_mib", f(last("io_read_b_max") / MIB if last("io_read_b_max") is not None else None)), ("io_write_max_dev_mib", f(last("io_write_b_max") / MIB if last("io_write_b_max") is not None else None)),
             ("pids_peak", str(int(mx("pids_peak") or mx("pids") or 0))),
             ("ev_high", str(last("ev_high"))), ("ev_max", str(last("ev_max"))), ("ev_oom_kill", str(last("ev_oom_kill"))),
             ("psi_cpu_some_s", f(delta("psi_cpu_some_us") / 1e6 if delta("psi_cpu_some_us") is not None else None, 2)), ("psi_mem_some_s", f(delta("psi_mem_some_us") / 1e6 if delta("psi_mem_some_us") is not None else None, 2)),
             ("psi_io_some_s", f(delta("psi_io_some_us") / 1e6 if delta("psi_io_some_us") is not None else None, 2)),
             ("load1_mean", f(statistics.mean(col("load1")), 2) if col("load1") else "NA"), ("load1_max", f(mx("load1"), 2)), ("runq_max", str(int(mx("runq") or 0))),
             ("mem_avail_min_mib", f(min(col("mem_avail_mib")), 0) if col("mem_avail_mib") else "NA"), ("cached_max_mib", f(mx("cached_mib"), 0)), ("dirty_max_mib", f(mx("dirty_mib"), 0)),
             ("disk_peak_mib", f(mx("disk_apparent_mib"))), ("disk_final_mib", f(end.get("disk_final_apparent_mib"))),
             ("pkg_c_max", f(mx("pkg_c"), 0)), ("throttle_ms", f(max(thr) - min(thr), 0) if thr else "NA"),
             ("sidecar_cpu_pct_of_core", f(100.0 * (end.get("self_cpu_s", rows[-1]["self_cpu_s"])) / dur, 2)),
             ("tick_interval_used_s", f(statistics.mean(dts), 3) if dts else "NA"), ("heavy_interval_mean_s", f(statistics.mean(hi), 2) if hi else "NA"), ("heavy_interval_max_s", f(max(hi), 2) if hi else "NA"),
             ("budget_pct", f(budget, 2) if budget is not None else "NA"), ("budget_met", "NA" if budget is None or not budget or not pc else ("1" if pc[-1] <= budget * 1.05 else "0")),
             ("end_reason", str(end.get("reason", "NA")))]
    if csv_out:
        import csv
        keys = list(rows[0].keys())
        with open(csv_out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            for r in rows:
                w.writerow(r)
    return "CGSIDECAR " + " ".join(f"{k}={v}" for k, v in parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", nargs="?", help="cgroup directory, docker container id, or pid")
    ap.add_argument("--out")
    ap.add_argument("--interval", type=float, default=1.0, help="seconds between ticks (default 1)")
    ap.add_argument("--cpu", type=int, default=int(os.environ.get("SIDECAR_CPU", "19")), help="core to pin to (default 19, $SIDECAR_CPU)")
    ap.add_argument("--cores", default=os.environ.get("WATCH_CORES", "0-11"), help="the timed cores (default 0-11, the mini's paper cpuset); the sidecar refuses to pin inside them")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dbdir", help="host-readable directory to walk for disk bytes (optional; normally none for a container)")
    ap.add_argument("--slow-every", type=float, default=2.0, help="seconds between the thermal, frequency, system pressure and dbdir reads (default 2)")
    ap.add_argument("--thermal-cpus", help="cores whose throttle time and frequency are read (default: the cgroup's cpuset)")
    ap.add_argument("--budget-pct", type=float, default=0.8)
    ap.add_argument("--heavy-max", type=float, default=10.0)
    ap.add_argument("--summarize", metavar="FILE")
    ap.add_argument("--csv")
    a = ap.parse_args()
    if a.summarize:
        print(summarize(a.summarize, a.csv))
        return
    if not a.target or not a.out:
        ap.error("TARGET and --out are required")
    run(a)


if __name__ == "__main__":
    main()
