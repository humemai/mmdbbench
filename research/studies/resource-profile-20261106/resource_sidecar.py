#!/usr/bin/env python3
"""REMOVE WHEN: the resource-profile standard (PROPOSAL.md) is adopted and moved into tools/, or dropped.

resource_sidecar.py PID --out FILE.jsonl [options]   sample a process tree from OUTSIDE, once per interval.
resource_sidecar.py --summarize FILE.jsonl [--csv OUT.csv]   one-line summary (and an optional CSV) of a sample file.

Why a sidecar: the studies' in-process probes (VmHWM, process_time, heap max) say little about where memory sits (anon versus file),
how much the disk grows and settles, what the engine reads and writes, or how loaded the machine was. This process reads /proc and
/sys only. It imports nothing of the study, sends no signal, takes no lock of the target (smaps_rollup is read once per second at most),
and by default runs no program inside the target (the jcmd heap probe is OFF unless --jcmd: it attaches to the JVM and takes a
safepoint; use it on untimed profile runs only, PROPOSAL.md section 5).

It pins ITSELF to one core (default 15, the lowest-power E-core; CORES.md: 0-3 are the user's, 6-7 the timed pair, 4-5 and 8-15 the
heavy lane) and renices itself to 10, and refuses cores 0-3 and 6-7 unless --force. Standard library only: runs under
`uv run --no-project python -I`.

One JSON object per line. First line {"type": "meta", ...}; then {"type": "s", ...} per tick; last {"type": "end", ...}.
Fields of a tick (memory in MiB; sums over the pid and its descendants found by a /proc scan every --tree-every seconds, so a child that
lives shorter than that is not seen; cumulative counters keep the last value of every pid ever seen, so they never drop when a child exits):
  t, el, dt, n_proc, tick
  rss_mib anon_mib file_mib shmem_mib hwm_mib      /proc/PID/status VmRSS, RssAnon, RssFile, RssShmem, VmHWM (hwm = SUM of the kernel peaks)
  pss_mib pss_anon_mib pss_file_mib pss_shmem_mib shared_mib private_mib   /proc/PID/smaps_rollup (only on smaps ticks, else null)
  cpu_user_s cpu_sys_s                              cumulative utime / stime
  threads fds                                       Threads (status) and entries of /proc/PID/fd, summed
  io_rchar io_wchar io_read_b io_write_b            cumulative /proc/PID/io (read_b/write_b = storage layer bytes)
  mem_avail_mib cached_mib dirty_mib swap_used_mib load1 runq    /proc/meminfo, /proc/loadavg (runq = runnable entities, including this process)
  cg_mem_mib cg_anon_mib cg_file_mib cg_shmem_mib cg_peak_mib   the root's cgroup v2 memory.current / memory.stat / memory.peak (never reset)
  self_cpu_s                                        this sidecar's own CPU (user + sys + reaped children)
  disk_apparent_mib disk_alloc_mib disk_files       the --dbdir walk (st_size, st_blocks * 512, files), every --slow-every seconds (default 2), else null
  pkg_c throttle_ms freq_khz                        package temperature, summed core_throttle_total_time_ms and mean scaling_cur_freq of --thermal-cpus
  jvm_pid jvm_heap_used_mib jvm_heap_committed_mib  only with --jcmd (GC.heap_info: instantaneous, not after a GC)
  heavy_interval_s heavy_cost_ms cheap_cost_ms pred_cpu_pct   self-tuning (appended 2026-11-06): the smaps_rollup interval in force, the CPU ms the heavy reads of this tick cost
                                                    (0 when none ran), the CPU ms of the cheap part of this tick, and the predicted mean own CPU in percent of one core

Self-tuning (the 1 percent rule of DECISIONS #240 point 11): smaps_rollup walks the page tables of the whole target, so one read costs about 20 ms per GiB of
resident memory (measured 2.1-2.6 percent of a core at a 1 s cadence on a 1.25 GiB target). The cheap reads (status, stat, io, loadavg, meminfo, cgroup) run at every tick.
The heavy reads (smaps_rollup, the child discovery, the --dbdir walk with the temperature, frequency and fd-count reads) are timed with thread CPU time; their
intervals start at the base values (1 s, --tree-every, --slow-every) and are stretched, cheapest class first and each class up to an equal share of what is left, so
that start-up + cheap + heavy stays under --budget-pct (default 0.8) of one core on average (the non-heavy part is averaged over at least 30 s). Cap --heavy-max (default 10 s). A credit gate backs the intervals: a due heavy read whose cost is not covered by budget * elapsed + 25 ms of CPU waits (the first read of a class and the cap always run), so the total, start-up included, cannot run ahead of the budget during the ramp of a short run. When the cap binds the prediction is above the budget
and the summary says so (budget_met=0). --budget-pct 0 turns tuning off (the fixed cadences of the first version).
"""
import argparse, glob, json, os, re, shutil, statistics, subprocess, sys, time

HZ = os.sysconf("SC_CLK_TCK")
MIB = 1048576.0
FORBIDDEN_CPUS = {0, 1, 2, 3, 6, 7}


def rd(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return None


def kv_kb(text):
    out = {}
    for line in (text or "").splitlines():
        k, _, v = line.partition(":")
        parts = v.split()
        if parts and parts[0].isdigit():
            out[k] = int(parts[0])
    return out


def parse_cpulist(s):
    out = []
    for part in (s or "").strip().split(","):
        if "-" in part:
            a, b = part.split("-")
            out.extend(range(int(a), int(b) + 1))
        elif part.strip().isdigit():
            out.append(int(part))
    return out


def stat_fields(pid):
    s = rd(f"/proc/{pid}/stat")
    if not s:
        return None
    rest = s[s.rindex(")") + 2:].split()   # rest[0] = state, rest[1] = ppid
    return {"state": rest[0], "ppid": int(rest[1]), "utime": int(rest[11]), "stime": int(rest[12]), "threads": int(rest[17])}


def descendants_fast(root):
    """root plus every descendant from /proc/PID/task/TID/children (CONFIG_PROC_CHILDREN): reads only the target tree, not the whole process table. None when the files are missing."""
    out, todo = [], [root]
    while todo:
        p = todo.pop()
        if p in out:
            continue
        out.append(p)
        try:
            for tid in os.listdir(f"/proc/{p}/task"):
                txt = rd(f"/proc/{p}/task/{tid}/children")
                if txt is None:
                    return None
                todo.extend(int(x) for x in txt.split())
        except OSError:
            pass
    return out


def descendants(root):
    """root plus every descendant, from one scan of /proc/*/stat (fallback)."""
    ppid = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            s = rd(f"/proc/{d}/stat")
            if s:
                try:
                    ppid[int(d)] = int(s[s.rindex(")") + 2:].split()[1])
                except (ValueError, IndexError):
                    pass
    kids = {}
    for p, q in ppid.items():
        kids.setdefault(q, []).append(p)
    out, todo = [], [root]
    while todo:
        p = todo.pop()
        if p in ppid or p == root:
            out.append(p)
            todo.extend(kids.get(p, []))
    return out


def walk_size(path):
    """(apparent bytes, allocated bytes, files) of a directory tree; vanishing files are skipped."""
    a = b = n = 0
    todo = [path]
    while todo:
        d = todo.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            todo.append(e.path)
                        else:
                            st = e.stat(follow_symlinks=False)
                            a += st.st_size
                            b += st.st_blocks * 512
                            n += 1
                    except OSError:
                        pass
        except OSError:
            pass
    return a, b, n


_UNIT = {"K": 1 / 1024.0, "M": 1.0, "G": 1024.0}


def _mib(num, unit):
    return int(num) * _UNIT[unit]


def parse_heap_info(text):
    """(used MiB, committed MiB) from `jcmd PID GC.heap_info` text of G1 (JDK 17-25), Parallel, Serial, ZGC or Shenandoah; None when unrecognised."""
    m = re.search(r"garbage-first heap\s+total(?: reserved)? (\d+)([KMG]),(?: committed (\d+)([KMG]),)? used (\d+)([KMG])", text)
    if m:
        committed = _mib(m.group(3), m.group(4)) if m.group(3) else _mib(m.group(1), m.group(2))
        return _mib(m.group(5), m.group(6)), committed
    used = comm = 0.0
    hit = False
    for m in re.finditer(r"^\s*(?:PSYoungGen|ParOldGen|PSOldGen|def new generation|tenured generation)\s+total (\d+)([KMG]), used (\d+)([KMG])", text, re.M):
        comm += _mib(m.group(1), m.group(2))
        used += _mib(m.group(3), m.group(4))
        hit = True
    if hit:
        return used, comm
    m = re.search(r"ZHeap\s+used (\d+)([KMG]), capacity (\d+)([KMG])", text)
    if m:
        return _mib(m.group(1), m.group(2)), _mib(m.group(3), m.group(4))
    m = re.search(r"Shenandoah Heap.*?(\d+)([KMG]) committed, (\d+)([KMG]) used", text)
    if m:
        return _mib(m.group(3), m.group(4)), _mib(m.group(1), m.group(2))
    return None


def find_jcmd():
    j = shutil.which("jcmd")
    if not j and os.environ.get("JAVA_HOME"):
        c = os.path.join(os.environ["JAVA_HOME"], "bin", "jcmd")
        j = c if os.access(c, os.X_OK) else None
    return j


def pkg_temp_path():
    for t in glob.glob("/sys/class/thermal/thermal_zone*/type"):
        if (rd(t) or "").strip() == "x86_pkg_temp":
            return os.path.join(os.path.dirname(t), "temp")
    return None


def cgroup_dir(pid):
    for line in (rd(f"/proc/{pid}/cgroup") or "").splitlines():
        if line.startswith("0::"):
            d = "/sys/fs/cgroup" + line[3:]
            return d if os.path.isdir(d) else None
    return None


def run(a):
    cpu = a.cpu
    if cpu in FORBIDDEN_CPUS and not a.force:
        sys.exit(f"resource_sidecar: core {cpu} is the user's or the timed pair's (CORES.md); pass another --cpu or --force")
    try:
        os.sched_setaffinity(0, {cpu})
    except OSError as e:
        sys.exit(f"resource_sidecar: cannot pin to core {cpu}: {e}")
    try:
        os.setpriority(os.PRIO_PROCESS, 0, 10)
    except OSError:
        pass
    root = a.pid
    if stat_fields(root) is None:
        sys.exit(f"resource_sidecar: pid {root} does not exist")
    base = {"smaps": a.smaps_every * a.interval if a.smaps_every else 1.0, "tree": a.tree_every, "slow": a.slow_every}   # seconds between heavy reads before tuning
    budget = a.budget_pct / 100.0
    cap = a.heavy_max
    ivl = dict(base)         # the intervals in force
    cost = {"smaps": None, "tree": None, "slow": None}   # EMA of the CPU seconds of one execution of each heavy class
    cheap_ema = None         # EMA of the CPU seconds of the cheap part of one tick
    ALPHA = 0.6              # fast: a cost that grows with the target's memory must be followed within a read or two
    heavy_cum = 0.0          # CPU seconds of all heavy reads so far
    GRACE = 0.025            # CPU seconds the sidecar may run ahead of budget * elapsed (about one smaps_rollup read of a 1 GiB target)
    last_run = {k: None for k in base}   # monotonic time of the last execution of each heavy class
    gap = {"smaps": base["smaps"]}       # the last real gap between two smaps_rollup reads
    pred_pct = None
    fds_last = 0
    thread_time = time.thread_time
    jcmd = find_jcmd() if a.jcmd else None
    jcmd_every = max(1, round(a.jcmd_every / a.interval))
    allowed = parse_cpulist(next((l.split(":")[1] for l in (rd(f"/proc/{root}/status") or "").splitlines() if l.startswith("Cpus_allowed_list")), ""))
    tcpus = parse_cpulist(a.thermal_cpus) if a.thermal_cpus else (allowed if 0 < len(allowed) < (os.cpu_count() or 99) else [])
    ptemp = pkg_temp_path()
    cg = cgroup_dir(root)
    out = open(a.out, "w", buffering=1)
    meta = {"type": "meta", "t": time.time(), "pid": root, "sidecar_pid": os.getpid(), "cmdline": (rd(f"/proc/{root}/cmdline") or "").replace("\0", " ").strip()[:300],
            "interval_s": a.interval, "smaps_every_s": base["smaps"], "tree_every_s": base["tree"], "slow_every_s": base["slow"], "budget_pct": a.budget_pct, "heavy_max_s": cap, "tuning": "water-fill-1",
            "cpu": cpu, "nice": 10,
            "dbdir": a.dbdir, "jcmd": jcmd, "jcmd_every_s": a.jcmd_every if jcmd else None, "cgroup": cg, "thermal_cpus": tcpus, "kernel": os.uname().release,
            "root_cpus_allowed": allowed}
    out.write(json.dumps(meta) + "\n")
    last = {}                # pid -> {"cpu": (u, s), "io": (4 values)} of every pid ever seen (cumulative counters survive a child's exit)
    pids = [root]
    pending = None           # (Popen, jvm pid) of a running jcmd
    jvm = (None, None, None)
    disk = (None, None, None)
    t_start = time.monotonic()
    t0 = t_start
    t_prev = t_start
    tick = 0
    due = {k: t_start for k in base}   # monotonic time of the next execution of each heavy class (all run at tick 0)
    slack = 0.5 * a.interval
    reason = "target gone"
    stopping = {"flag": False}
    import signal
    signal.signal(signal.SIGTERM, lambda *_: stopping.update(flag=True))
    signal.signal(signal.SIGINT, lambda *_: stopping.update(flag=True))
    while not stopping["flag"]:
        now = time.monotonic()
        ct0 = thread_time()
        run_h = {k: now >= due[k] - slack for k in base}
        if budget > 0:   # credit gate: a due read that is not paid for by budget * elapsed (+ GRACE) waits, until --heavy-max forces it (the first read of each class always runs)
            for k in base:
                if run_h[k] and cost[k] is not None and cost[k] > 0.002 and now - last_run[k] < cap and time.process_time() + cost[k] > budget * (now - t0) + GRACE:
                    run_h[k] = False
        spent = {"smaps": 0.0, "tree": 0.0, "slow": 0.0}
        rf = stat_fields(root)
        if rf is None or rf["state"] in ("Z", "X"):
            if not any(stat_fields(p) for p in pids if p != root):
                break
        if run_h["tree"]:
            c0 = thread_time()
            pids = (descendants_fast(root) or descendants(root)) if rf is not None else [p for p in pids if stat_fields(p)]
            spent["tree"] = thread_time() - c0
        row = {"type": "s", "t": time.time(), "el": round(now - t0, 3), "dt": round(now - t_prev, 3), "tick": tick}
        t_prev = now
        smaps_tick = run_h["smaps"]
        rss = anon = fil = shm = hwm = 0
        sm = {"Pss": 0, "Pss_Anon": 0, "Pss_File": 0, "Pss_Shmem": 0, "Shared": 0, "Private": 0}
        sm_n = 0
        thr = n = 0
        fds = fds_last
        fds_now = 0
        for p in pids:
            st = kv_kb(rd(f"/proc/{p}/status"))
            sf = stat_fields(p)
            if not st or sf is None or sf["state"] in ("Z", "X"):
                continue
            n += 1
            rss += st.get("VmRSS", 0); anon += st.get("RssAnon", 0); fil += st.get("RssFile", 0); shm += st.get("RssShmem", 0); hwm += st.get("VmHWM", 0)
            thr += st.get("Threads", sf["threads"])
            if run_h["slow"]:   # a heavy read when a JVM holds thousands of mapped files: carried forward between reads
                c0 = thread_time()
                try:
                    fds_now += len(os.listdir(f"/proc/{p}/fd"))
                except OSError:
                    pass
                spent["slow"] += thread_time() - c0
            ent = last.setdefault(p, {})
            ent["cpu"] = (sf["utime"], sf["stime"])
            txt = rd(f"/proc/{p}/io")
            if txt:
                d = {l.split(":")[0]: int(l.split(":")[1]) for l in txt.splitlines() if ":" in l}
                ent["io"] = (d.get("rchar", 0), d.get("wchar", 0), d.get("read_bytes", 0), d.get("write_bytes", 0))
            if smaps_tick:
                c0 = thread_time()
                s = kv_kb(rd(f"/proc/{p}/smaps_rollup"))
                spent["smaps"] += thread_time() - c0
                if s:
                    sm_n += 1
                    sm["Pss"] += s.get("Pss", 0); sm["Pss_Anon"] += s.get("Pss_Anon", 0); sm["Pss_File"] += s.get("Pss_File", 0); sm["Pss_Shmem"] += s.get("Pss_Shmem", 0)
                    sm["Shared"] += s.get("Shared_Clean", 0) + s.get("Shared_Dirty", 0); sm["Private"] += s.get("Private_Clean", 0) + s.get("Private_Dirty", 0)
        row["n_proc"] = n
        row.update(rss_mib=rss / 1024.0, anon_mib=anon / 1024.0, file_mib=fil / 1024.0, shmem_mib=shm / 1024.0, hwm_mib=hwm / 1024.0)
        for k, f in (("pss_mib", "Pss"), ("pss_anon_mib", "Pss_Anon"), ("pss_file_mib", "Pss_File"), ("pss_shmem_mib", "Pss_Shmem"), ("shared_mib", "Shared"), ("private_mib", "Private")):
            row[k] = sm[f] / 1024.0 if sm_n else None
        row["cpu_user_s"] = sum(e["cpu"][0] for e in last.values() if "cpu" in e) / HZ
        row["cpu_sys_s"] = sum(e["cpu"][1] for e in last.values() if "cpu" in e) / HZ
        row["threads"] = thr
        if run_h["slow"] and n:
            fds_last = fds_now
            fds = fds_now
        row["fds"] = fds
        for i, k in enumerate(("io_rchar", "io_wchar", "io_read_b", "io_write_b")):
            row[k] = sum(e["io"][i] for e in last.values() if "io" in e)
        mi = kv_kb(rd("/proc/meminfo"))
        row["mem_avail_mib"] = mi.get("MemAvailable", 0) / 1024.0
        row["cached_mib"] = mi.get("Cached", 0) / 1024.0
        row["dirty_mib"] = mi.get("Dirty", 0) / 1024.0
        row["swap_used_mib"] = (mi.get("SwapTotal", 0) - mi.get("SwapFree", 0)) / 1024.0
        la = (rd("/proc/loadavg") or "0 0 0 0/0").split()
        row["load1"] = float(la[0])
        row["runq"] = int(la[3].split("/")[0])
        if cg:
            cur = (rd(cg + "/memory.current") or "").strip()
            pk = (rd(cg + "/memory.peak") or "").strip()
            ms = {l.split()[0]: int(l.split()[1]) for l in (rd(cg + "/memory.stat") or "").splitlines() if len(l.split()) == 2}
            row["cg_mem_mib"] = int(cur) / MIB if cur.isdigit() else None
            row["cg_peak_mib"] = int(pk) / MIB if pk.isdigit() else None
            row["cg_anon_mib"] = ms.get("anon", 0) / MIB if ms else None
            row["cg_file_mib"] = ms.get("file", 0) / MIB if ms else None
            row["cg_shmem_mib"] = ms.get("shmem", 0) / MIB if ms else None
        slow = run_h["slow"]
        c0 = thread_time()
        if slow and a.dbdir:
            disk = tuple(x / MIB if i < 2 else x for i, x in enumerate(walk_size(a.dbdir)))
        row["disk_apparent_mib"], row["disk_alloc_mib"], row["disk_files"] = disk if slow else (None, None, None)
        if slow:
            row["pkg_c"] = int((rd(ptemp) or "0").strip()) / 1000.0 if ptemp else None
            row["throttle_ms"] = sum(int((rd(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_total_time_ms") or "0").strip() or 0) for c in tcpus) if tcpus else None
            fr = [int((rd(f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_cur_freq") or "0").strip() or 0) for c in tcpus]
            row["freq_khz"] = statistics.mean(fr) if fr and any(fr) else None
            spent["slow"] += thread_time() - c0
        if jcmd:
            if pending is not None and pending[0].poll() is not None:
                txt = pending[0].stdout.read().decode(errors="replace")
                r = parse_heap_info(txt)
                jvm = (pending[1], r[0], r[1]) if r else (pending[1], None, None)
                pending = None
            if pending is None and tick % jcmd_every == 0:
                jp = next((p for p in pids if (rd(f"/proc/{p}/comm") or "").strip() == "java"), None)
                if jp:
                    pending = (subprocess.Popen([jcmd, str(jp), "GC.heap_info"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL), jp)
            row["jvm_pid"], row["jvm_heap_used_mib"], row["jvm_heap_committed_mib"] = jvm
        ts = os.times()
        row["self_cpu_s"] = ts.user + ts.system + ts.children_user + ts.children_system
        # self-tuning: update the cost of the heavy classes that ran, the cost of the cheap part, then the intervals (cheapest class first, equal share of the rest)
        heavy_now = sum(spent.values())
        heavy_cum += heavy_now
        cheap_now = max(thread_time() - ct0 - heavy_now, 0.0)
        cheap_ema = cheap_now if cheap_ema is None else ALPHA * cheap_now + (1 - ALPHA) * cheap_ema
        # everything that is not a heavy read (start-up, the cheap reads, the JSON writes) as a rate over at least 30 s: a 20 s run still carries its 0.03 s start-up
        base_rate = (time.process_time() - heavy_cum) / max(time.monotonic() - t0, 30.0)
        for k in base:
            if run_h[k]:
                cost[k] = spent[k] if cost[k] is None else ALPHA * spent[k] + (1 - ALPHA) * cost[k]
                due[k] = max(due[k] + ivl[k], now)
                if k == "smaps" and last_run[k] is not None:
                    gap[k] = now - last_run[k]
                last_run[k] = now
        if budget > 0:
            left = max(budget - base_rate, 0.1 * budget)
            todo = sorted(base, key=lambda k: (cost[k] or 0.0) / base[k])
            for i, k in enumerate(todo):
                c = cost[k] or 0.0
                share = max(left, 0.0) / (len(todo) - i)
                if base[k] >= cap or c / base[k] <= share:
                    ivl[k] = base[k]
                else:
                    ivl[k] = min(cap, c / share) if share > 0 else cap
                left -= c / ivl[k]
        pred_pct = 100.0 * (base_rate + sum((cost[k] or 0.0) / ivl[k] for k in base))
        row["heavy_interval_s"] = round(gap["smaps"], 3)
        row["heavy_cost_ms"] = round(1000.0 * heavy_now, 3)
        row["cheap_cost_ms"] = round(1000.0 * cheap_now, 3)
        row["pred_cpu_pct"] = round(pred_pct, 3)
        out.write(json.dumps(row, separators=(",", ":")) + "\n")
        tick += 1
        nxt = t_start + tick * a.interval
        dly = nxt - time.monotonic()
        if dly > 0:
            time.sleep(dly)
        else:
            t_start += -dly   # fell behind (a slow walk): do not try to catch up
    if stopping["flag"]:
        reason = "signal"
    if pending is not None:
        pending[0].kill()
    end = {"type": "end", "t": time.time(), "el": round(time.monotonic() - t0, 3), "ticks": tick, "reason": reason}
    if a.dbdir:   # the settled disk reading: the target has exited and closed its files
        w = walk_size(a.dbdir)
        end.update(disk_final_apparent_mib=w[0] / MIB, disk_final_alloc_mib=w[1] / MIB, disk_final_files=w[2])
    ts = os.times()
    end["self_cpu_s"] = ts.user + ts.system + ts.children_user + ts.children_system
    end.update(heavy_interval_target_s={k: round(v, 3) for k, v in ivl.items()}, heavy_interval_last_gap_s=round(gap["smaps"], 3), heavy_cost_ms={k: (None if v is None else round(1000.0 * v, 3)) for k, v in cost.items()},
               cheap_cost_ms=None if cheap_ema is None else round(1000.0 * cheap_ema, 3), pred_cpu_pct=pred_pct)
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
    live = [r for r in rows if r["n_proc"] > 0] or rows
    if not live:
        return "SIDECAR samples=0"

    def col(k, rs=None):
        return [r[k] for r in (rs if rs is not None else live) if r.get(k) is not None]

    def mx(k):
        v = col(k)
        return max(v) if v else None

    def settled(k):   # median of the last 5 live samples (the process at its close, before it exits)
        v = col(k)[-5:]
        return statistics.median(v) if v else None

    def f(x, nd=1):
        return "NA" if x is None else f"{x:.{nd}f}"

    dur = rows[-1]["el"] or 1e-9
    cpu = (live[-1]["cpu_user_s"] + live[-1]["cpu_sys_s"])
    thr = col("throttle_ms")
    parts = [("samples", str(len(rows))), ("dur_s", f(dur)), ("interval_s", str(meta.get("interval_s"))),
             ("rss_peak_mib", f(mx("rss_mib"))), ("rss_settled_mib", f(settled("rss_mib"))), ("hwm_sum_mib", f(mx("hwm_mib"))),
             ("pss_peak_mib", f(mx("pss_mib"))), ("pss_settled_mib", f(settled("pss_mib"))),
             ("anon_peak_mib", f(mx("anon_mib"))), ("file_peak_mib", f(mx("file_mib"))), ("anon_settled_mib", f(settled("anon_mib"))), ("file_settled_mib", f(settled("file_mib"))),
             ("shared_peak_mib", f(mx("shared_mib"))),
             ("disk_peak_mib", f(mx("disk_apparent_mib"))), ("disk_final_mib", f(end.get("disk_final_apparent_mib"))), ("disk_final_alloc_mib", f(end.get("disk_final_alloc_mib"))),
             ("io_read_mib", f(live[-1]["io_read_b"] / MIB)), ("io_write_mib", f(live[-1]["io_write_b"] / MIB)),
             ("rchar_mib", f(live[-1]["io_rchar"] / MIB)), ("wchar_mib", f(live[-1]["io_wchar"] / MIB)),
             ("cpu_s", f(cpu)), ("cpu_cores_mean", f(cpu / dur, 2)), ("threads_max", str(int(mx("threads") or 0))), ("fds_max", str(int(mx("fds") or 0))), ("procs_max", str(int(mx("n_proc") or 0))),
             ("load1_mean", f(statistics.mean(col("load1")), 2)), ("load1_max", f(mx("load1"), 2)), ("runq_max", str(int(mx("runq") or 0))),
             ("mem_avail_min_mib", f(min(col("mem_avail_mib")), 0)), ("cached_max_mib", f(mx("cached_mib"), 0)),
             ("cg_peak_mib", f(mx("cg_peak_mib"))), ("pkg_c_max", f(mx("pkg_c"), 0)), ("throttle_ms", f(max(thr) - min(thr), 0) if thr else "NA"),
             ("jvm_heap_used_max_mib", f(mx("jvm_heap_used_mib"))), ("jvm_heap_committed_max_mib", f(mx("jvm_heap_committed_mib"))),
             ("sidecar_cpu_pct_of_core", f(100.0 * (end.get("self_cpu_s", rows[-1]["self_cpu_s"])) / dur, 2))]
    # appended 2026-11-06 (self-tuning): the interval really used between ticks, the smaps_rollup interval in force, how many smaps readings exist, whether the budget could be met
    dts = [r["dt"] for r in rows[1:]]
    hi = col("heavy_interval_s", rows)
    pc = col("pred_cpu_pct", rows)
    budget = meta.get("budget_pct")
    parts += [("tick_interval_used_s", f(statistics.mean(dts), 3) if dts else "NA"), ("heavy_interval_mean_s", f(statistics.mean(hi), 2) if hi else "NA"), ("heavy_interval_max_s", f(max(hi), 2) if hi else "NA"),
              ("smaps_readings", str(len(col("pss_mib", rows)))), ("budget_pct", f(budget, 2) if budget is not None else "NA"),
              ("budget_met", "NA" if budget is None or not budget or not pc else ("1" if pc[-1] <= budget * 1.05 else "0"))]
    if csv_out:
        import csv
        keys = list(rows[0].keys())
        with open(csv_out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            for r in rows:
                w.writerow(r)
    return "SIDECAR " + " ".join(f"{k}={v}" for k, v in parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pid", nargs="?", type=int)
    ap.add_argument("--out")
    ap.add_argument("--interval", type=float, default=1.0, help="seconds between ticks (default 1; 0.25 optional)")
    ap.add_argument("--cpu", type=int, default=int(os.environ.get("SIDECAR_CPU", "15")), help="core to pin to (default 15, $SIDECAR_CPU)")
    ap.add_argument("--force", action="store_true", help="allow cores 0-3 and 6-7 (never in a timed study)")
    ap.add_argument("--dbdir", help="directory to walk for disk bytes")
    ap.add_argument("--slow-every", type=float, default=2.0, help="seconds between the db-dir walk, temperature and frequency reads (default 2)")
    ap.add_argument("--smaps-every", type=int, default=0, help="ticks between smaps_rollup reads at the start (default: about once per second; the self-tuning stretches it)")
    ap.add_argument("--tree-every", type=float, default=2.0, help="seconds between /proc scans for new children (default 2)")
    ap.add_argument("--thermal-cpus", help="cores whose throttle time and frequency are read (default: the target's pinned cores)")
    ap.add_argument("--budget-pct", type=float, default=0.8, help="self-tuning: own CPU budget in percent of one core, on average, start-up included (default 0.8; 0 = fixed cadences)")
    ap.add_argument("--heavy-max", type=float, default=10.0, help="self-tuning: longest interval between heavy reads in seconds (default 10)")
    ap.add_argument("--jcmd", action="store_true", help="also run `jcmd PID GC.heap_info` on the first java process of the tree (attaches to the JVM, takes a safepoint: untimed profile runs only)")
    ap.add_argument("--jcmd-every", type=float, default=10.0)
    ap.add_argument("--summarize", metavar="FILE")
    ap.add_argument("--csv")
    a = ap.parse_args()
    if a.summarize:
        print(summarize(a.summarize, a.csv))
        return
    if not a.pid or not a.out:
        ap.error("PID and --out are required")
    run(a)


if __name__ == "__main__":
    main()
