#!/usr/bin/env python3
"""REMOVE WHEN: the resource-profile standard (DECISIONS #240 point 11) is moved into tools/, or dropped.

resource_watch.py [--cores 6,7] [--interval 5] [--outroot DIR] [--cpu 15] [--once | --dry-list] [--skip SUBSTR ...]

The attach-by-discovery watcher of the resource profile (PROPOSAL.md section 5, decision 2026-11-06): no study script is edited. Every
POLL seconds it lists /proc and looks for processes that are pinned inside the timed cores (Cpus_allowed_list is a non-empty subset of
--cores, default 6,7: the definition quiet_build.sh and laptop_noise.py already use) and that are not already watched. For each such
ROOT it starts resource_sidecar.py (the same sampler the self-test proves) on its pid, waits until the sidecar ends (it ends by itself
when the process tree has gone), writes the .summary and .csv, and records start and end epoch so the studies' `.meta` t0/t1 can be
joined to the profile afterwards.

What is a root: a process that is not a kernel thread, not a utility or a shell (SHELLS below: bash, sleep, cp, taskset ...), whose
command line mentions none of DENY (night guard, queue scripts, the noise logger, the sidecar and this watcher), that matches no skip
pattern, and that has no pinned ancestor of the same kind (children of a watched process are covered by its tree: the sidecar sums the
tree) . A shell that is itself pinned is never a root; its pinned children are.

Where the profile goes (never into a study's own result files): if the process environment has OUT and the output folder exists
(study folder from a `/repros/<name>/` path in the command line or the cwd; a relative OUT is taken inside the study folder), then
`<OUT>/sc/<t0>-<pid>.jsonl` (t0 = integer epoch of the process start, the same clock as the `.meta` t0). Otherwise
`<outroot>/<date>/<t0>-<pid>.jsonl`. Next to the .jsonl: `.summary` (the SIDECAR line), `.csv`, `.err`, `.watch.json` (pid, command, start,
attach and end epoch, paths, why). `<outroot>/watch.jsonl` is the registry (attach, end, heartbeat every 10 min with the watcher's own CPU, stop).

Database directory for the disk columns: the last command-line argument that is an existing directory outside any `/repros/` source
tree, else $BENCH_WORK; it is used only when it holds at most --max-files entries (else the disk walk is skipped and the registry says so).

Cost and safety: it pins ITSELF to --cpu (default 15) and renices itself to 10 (refuses cores 0-3 and 6-7 unless --force); reads /proc only;
a pid is read once and cached (young processes are re-read for 3 s, because a fork that has not yet run taskset looks unpinned); candidate
details (command line, environment, cwd) are read only for the rare pinned ones; it never signals, ptraces or writes to a watched
process (the only signals it sends go to its own sidecars on shutdown); the jcmd heap probe is never enabled (untimed profile runs only,
DECISIONS #240 point 11). Skip list: a pattern per line in <outroot>/skip.txt (re-read every poll) or --skip: a process is not attached
when any pattern occurs in its command line, cwd, OUT or study folder.

--dry-list: one poll, prints what would be attached and what was skipped and why; no pinning, no files, no processes started.
--once: one poll, attaches to what it finds, waits for those sidecars to end, exits (testing). --max-seconds N: stop gracefully after N s.
Standard library only; run it as `uv run --no-project python -I resource_watch.py ...` (resource_watch.sh does).
"""
import argparse, json, os, re, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import resource_sidecar as rs   # our own file: cpu-list parser, forbidden cores, summarize()

HZ = os.sysconf("SC_CLK_TCK")
# utilities and shells: never roots (a pinned `cp -a` of a database copy, the study's own bash, sleep, flock ...)
SHELLS = {"bash", "sh", "dash", "zsh", "fish", "ksh", "sleep", "flock", "timeout", "tail", "head", "cat", "cp", "mv", "rm", "ln", "ls", "find", "du", "df", "stat",
          "mkdir", "touch", "chmod", "date", "tar", "gzip", "zstd", "xz", "rsync", "sha256sum", "sha1sum", "md5sum", "awk", "mawk", "gawk", "sed", "grep", "ugrep",
          "cut", "tr", "sort", "uniq", "wc", "tee", "xargs", "env", "nice", "ionice", "taskset", "chrt", "setsid", "systemd-run", "dd", "sync", "cmp", "diff", "ps", "pgrep"}
# command-line fragments that mark our own and the lane's machinery (CORES.md): the night guard and queue scripts, the noise logger, this tool
DENY = ("night_guard", "night_queue", "night_lib", "measure_queue", "quiet_build", "quiet_gate", "laptop_noise", "timed_idle", "check_timed_runners",
        "resource_sidecar", "resource_watch", "with_sidecar", "queue_status", "/claude")
PF_KTHREAD = 0x00200000
YOUNG_S = 3.0


def now_uptime():
    try:
        return float(rs.rd("/proc/uptime").split()[0])
    except (AttributeError, ValueError, IndexError):
        return 0.0


def boot_time():
    for line in (rs.rd("/proc/stat") or "").splitlines():
        if line.startswith("btime "):
            return int(line.split()[1])
    return int(time.time() - now_uptime())


def read_entry(pid, uptime):
    """(ppid, cpus frozenset, kthread, young) of one pid, or None when it is gone. Two small reads."""
    s = rs.rd(f"/proc/{pid}/stat")
    if not s or ")" not in s:
        return None
    rest = s[s.rindex(")") + 2:].split()
    try:
        ppid, flags, start = int(rest[1]), int(rest[6]), int(rest[19])
    except (IndexError, ValueError):
        return None
    cpus = frozenset()
    if not flags & PF_KTHREAD and pid != 2 and ppid != 2:
        for line in (rs.rd(f"/proc/{pid}/status") or "").splitlines():
            if line.startswith("Cpus_allowed_list"):
                cpus = frozenset(rs.parse_cpulist(line.split(":", 1)[1]))
                break
    kthread = bool(flags & PF_KTHREAD) or pid == 2 or ppid == 2
    return {"ppid": ppid, "cpus": cpus, "kthread": kthread, "young": (uptime - start / HZ) < YOUNG_S}


class Table:
    """pid -> entry, refreshed from a directory listing; entries of young processes are re-read until they are 3 s old."""

    def __init__(self):
        self.info = {}

    def refresh(self):
        up = now_uptime()
        live = {int(x) for x in os.listdir("/proc") if x.isdigit()}
        for p in [p for p in self.info if p not in live]:
            del self.info[p]
        for p in live:
            e = self.info.get(p)
            if e is None or e["young"]:
                n = read_entry(p, up)
                if n is None:
                    self.info.pop(p, None)
                else:
                    self.info[p] = n
        return self.info


def comm_of(pid):
    s = rs.rd(f"/proc/{pid}/stat") or ""
    return s[s.index("(") + 1:s.rindex(")")] if "(" in s else ""


def cmdline_of(pid):
    return [a for a in (rs.rd(f"/proc/{pid}/cmdline") or "").split("\0") if a]


def environ_of(pid, keys=("OUT", "BENCH_WORK")):
    out = {}
    for item in (rs.rd(f"/proc/{pid}/environ") or "").split("\0"):
        k, _, v = item.partition("=")
        if k in keys:
            out[k] = v
    return out


def cwd_of(pid):
    try:
        return os.readlink(f"/proc/{pid}/cwd")
    except OSError:
        return ""


def discover(info, cores, watched, comm, cmdline, cwd, environ, skips, own_pids=()):
    """Pure function over a pid table. Returns (roots, skipped): roots = [pid] to attach to, skipped = [(pid, reason)] for pinned ones left alone.
    info: pid -> {ppid, cpus, kthread}; watched: pids that already have a sidecar (and, through their ancestry, their descendants)."""
    cores = frozenset(cores)
    pinned = [p for p, e in info.items() if not e["kthread"] and e["cpus"] and e["cpus"] <= cores and p not in own_pids]
    skipped, cand = [], {}
    for p in pinned:
        c = comm(p)
        args = cmdline(p)
        joined = " ".join(args)
        if c in SHELLS:
            skipped.append((p, f"shell or utility ({c})"))
        elif not args:
            skipped.append((p, "no command line (exiting or zombie)"))
        elif any(d in joined for d in DENY):
            skipped.append((p, "lane or profile machinery"))
        else:
            cand[p] = (c, args)

    def ancestors(p):
        seen = set()
        q = info.get(p, {}).get("ppid", 0)
        while q > 1 and q in info and q not in seen:
            seen.add(q)
            yield q
            q = info[q]["ppid"]

    roots = []
    for p in sorted(cand):
        if p in watched:
            continue
        anc = list(ancestors(p))
        if any(a in watched for a in anc):
            continue   # covered by the sidecar of its ancestor (it sums the tree)
        if any(a in cand for a in anc):
            continue   # the topmost candidate of the tree is the root
        hay = " ".join([" ".join(cand[p][1]), cwd(p), " ".join(f"{k}={v}" for k, v in environ(p).items()), study_dir(cand[p][1], cwd(p)) or ""])
        hit = next((s for s in skips if s and s in hay), None)
        if hit:
            skipped.append((p, f"skip pattern '{hit}'"))
            continue
        roots.append(p)
    return roots, sorted(skipped)


def study_dir(args, cwd):
    """The study folder: the `/repros/<name>` prefix of a command-line argument or of the cwd."""
    for a in list(args) + [cwd or ""]:
        m = re.match(r"(/.*?/repros/[^/]+)(?:/|$)", a)
        if m:
            return m.group(1)
    return None


def count_entries(path, cap):
    n = 0
    for _r, dirs, files in os.walk(path):
        n += len(dirs) + len(files)
        if n > cap:
            return n
    return n


def derive_dbdir(args, env, max_files):
    """(dbdir or None, note)."""
    cands = [a for a in reversed(args) if a.startswith("/") and os.path.isdir(a) and "/repros/" not in a + "/" and a.rstrip("/") not in ("", "/tmp", os.path.expanduser("~"))]
    if env.get("BENCH_WORK") and os.path.isdir(env["BENCH_WORK"]):
        cands.append(env["BENCH_WORK"])
    for d in cands:
        n = count_entries(d, max_files)
        if n <= max_files:
            return d, f"dbdir from {'argument' if d in args else 'BENCH_WORK'}"
        return None, f"dbdir {d} skipped: more than {max_files} entries"
    return None, "no database directory derived"


def derive_out(pid, args, cwd, env, outroot, t0_int, date):
    """(output folder, study folder, reason). Never creates anything inside a study except `<OUT>/sc`."""
    sd = study_dir(args, cwd)
    o = env.get("OUT")
    if o:
        base = o if o.startswith("/") else os.path.join(sd or cwd or "", o)
        if os.path.isdir(base):
            return os.path.join(base, "sc"), sd, "next to the study's OUT"
    return os.path.join(outroot, date), sd, "no usable OUT: scratch folder"


def start_epoch(pid, btime):
    s = rs.rd(f"/proc/{pid}/stat") or ""
    try:
        return btime + int(s[s.rindex(")") + 2:].split()[19]) / HZ
    except (ValueError, IndexError):
        return None


def last_row(path):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 8192))
            lines = [l for l in f.read().decode(errors="replace").splitlines() if l.strip()]
        return json.loads(lines[-1]) if lines else None
    except (OSError, ValueError):
        return None


class Watcher:
    def __init__(self, a):
        self.a = a
        self.cores = rs.parse_cpulist(a.cores)
        self.table = Table()
        self.btime = boot_time()
        self.live = {}      # pid -> record of a running sidecar
        self.done = set()   # (pid, start ticks epoch) already handled
        self.stop = False
        self.t_start = time.monotonic()
        self.registry = None

    def reg(self, **kw):
        if self.registry is None:
            os.makedirs(self.a.outroot, exist_ok=True)
            self.registry = open(os.path.join(self.a.outroot, "watch.jsonl"), "a", buffering=1)
        kw["t"] = time.time()
        self.registry.write(json.dumps(kw) + "\n")

    def skips(self):
        out = list(self.a.skip or [])
        txt = rs.rd(os.path.join(self.a.outroot, "skip.txt"))
        out += [l.strip() for l in (txt or "").splitlines() if l.strip() and not l.startswith("#")]
        return out

    def poll(self, dry=False):
        info = self.table.refresh()
        own = {os.getpid()} | {r["sc"].pid for r in self.live.values()}
        roots, skipped = discover(info, self.cores, set(self.live), comm_of, cmdline_of, cwd_of, environ_of, self.skips(), own)
        roots = [p for p in roots if (p, start_epoch(p, self.btime)) not in self.done]
        if dry:
            return roots, skipped
        for p in roots:
            self.attach(p)
        return roots, skipped

    def attach(self, pid):
        a = self.a
        args, cwd, env = cmdline_of(pid), cwd_of(pid), environ_of(pid)
        st = start_epoch(pid, self.btime)
        if st is None or not args:
            return
        date = time.strftime("%Y-%m-%d", time.localtime(st))
        folder, sd, why = derive_out(pid, args, cwd, env, a.outroot, int(st), date)
        dbdir, dbnote = derive_dbdir(args, env, a.max_files)
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            folder = os.path.join(a.outroot, date)
            os.makedirs(folder, exist_ok=True)
            why += "; OUT not writable"
        stem = os.path.join(folder, f"{int(st)}-{pid}")
        cmd = [sys.executable, "-I", os.path.join(HERE, "resource_sidecar.py"), str(pid), "--out", stem + ".jsonl", "--interval", str(a.sidecar_interval),
               "--cpu", str(a.cpu), "--slow-every", str(a.slow_every)]
        if dbdir:
            cmd += ["--dbdir", dbdir]
        if a.force:
            cmd += ["--force"]
        err = open(stem + ".err", "w")
        try:
            sc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err, start_new_session=True, cwd="/")
        finally:
            err.close()
        rec = {"pid": pid, "sc": sc, "stem": stem, "start": st, "attach": time.time(), "args": args, "cwd": cwd, "OUT": env.get("OUT"), "study": sd, "dbdir": dbdir,
               "note": f"{why}; {dbnote}"}
        self.live[pid] = rec
        meta = {k: v for k, v in rec.items() if k != "sc"}
        meta.update(cmd=" ".join(args)[:400], jsonl=stem + ".jsonl", late_s=round(rec["attach"] - st, 1), cores=a.cores, start_epoch=meta.pop("start"), attach_epoch=meta.pop("attach"))
        meta.pop("args")
        with open(stem + ".watch.json", "w") as f:
            json.dump(meta, f, indent=1)
        self.reg(event="attach", pid=pid, start_epoch=st, attach_epoch=rec["attach"], jsonl=stem + ".jsonl", cmd=" ".join(args)[:200], note=rec["note"])

    def reap(self):
        for pid in [p for p, r in self.live.items() if r["sc"].poll() is not None]:
            self.finish(pid)

    def finish(self, pid):
        r = self.live.pop(pid)
        stem = r["stem"]
        end = last_row(stem + ".jsonl") or {}
        end_epoch = end.get("t") if end.get("type") == "end" else time.time()
        summary = ""
        try:
            if os.path.getsize(stem + ".jsonl") > 0:
                summary = rs.summarize(stem + ".jsonl", stem + ".csv")
        except Exception as e:   # a summary failure must not stop the watcher
            summary = f"SIDECAR summary failed: {e!r}"
        with open(stem + ".summary", "w") as f:
            f.write(summary + "\n")
        try:
            meta = json.load(open(stem + ".watch.json"))
            meta.update(end_epoch=end_epoch, sidecar_rc=r["sc"].returncode, end_reason=end.get("reason"))
            with open(stem + ".watch.json", "w") as f:
                json.dump(meta, f, indent=1)
        except (OSError, ValueError):
            pass
        self.done.add((pid, r["start"]))
        self.reg(event="end", pid=pid, start_epoch=r["start"], end_epoch=end_epoch, sidecar_rc=r["sc"].returncode, jsonl=stem + ".jsonl", summary=summary[:600])

    def self_cpu(self):
        t = os.times()
        return t.user + t.system

    def shutdown(self):
        for r in self.live.values():
            try:
                r["sc"].terminate()   # our own sidecar only; it writes its end row and the settled disk reading
            except OSError:
                pass
        deadline = time.time() + 15
        for pid in list(self.live):
            try:
                self.live[pid]["sc"].wait(timeout=max(0.1, deadline - time.time()))
            except subprocess.TimeoutExpired:
                self.live[pid]["sc"].kill()
                self.live[pid]["sc"].wait()
            self.finish(pid)

    def run(self):
        a = self.a
        self.reg(event="start", pid=os.getpid(), cores=a.cores, poll_s=a.interval, cpu=a.cpu, boot=self.btime, skip_file=os.path.join(a.outroot, "skip.txt"))
        signal.signal(signal.SIGTERM, lambda *_: setattr(self, "stop", True))
        signal.signal(signal.SIGINT, lambda *_: setattr(self, "stop", True))
        beat = time.monotonic() + 600
        tick = 0
        while not self.stop:
            self.reap()
            roots, _ = self.poll()
            tick += 1
            if a.once:
                while self.live and not self.stop:
                    time.sleep(0.5)
                    self.reap()
                break
            if a.max_seconds and time.monotonic() - self.t_start >= a.max_seconds:
                break
            if time.monotonic() >= beat:
                el = time.monotonic() - self.t_start
                self.reg(event="heartbeat", watching=sorted(self.live), self_cpu_s=round(self.self_cpu(), 3), uptime_s=round(el), self_cpu_pct_of_core=round(100 * self.self_cpu() / el, 3))
                beat += 600
            end = time.monotonic() + a.interval   # sleep in slices so a stop signal is acted on within half a second
            while not self.stop and time.monotonic() < end:
                time.sleep(min(0.5, max(0.01, end - time.monotonic())))
        self.shutdown()
        el = time.monotonic() - self.t_start
        self.reg(event="stop", self_cpu_s=round(self.self_cpu(), 3), uptime_s=round(el, 1), self_cpu_pct_of_core=round(100 * self.self_cpu() / max(el, 1e-9), 3), polls=tick)
        print(f"WATCH stop polls={tick} uptime_s={el:.1f} self_cpu_s={self.self_cpu():.3f} self_cpu_pct_of_core={100 * self.self_cpu() / max(el, 1e-9):.3f}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cores", default=os.environ.get("WATCH_CORES", "6,7"), help="the timed cores to watch (default 6,7)")
    ap.add_argument("--interval", type=float, default=5.0, help="seconds between /proc polls (default 5)")
    ap.add_argument("--outroot", default=os.path.expanduser("~/build-scratch/resource-profile"))
    ap.add_argument("--cpu", type=int, default=int(os.environ.get("SIDECAR_CPU", "15")), help="core for the watcher and its sidecars (default 15)")
    ap.add_argument("--force", action="store_true", help="allow cores 0-3 and 6-7 for the watcher (never in production)")
    ap.add_argument("--sidecar-interval", type=float, default=1.0)
    ap.add_argument("--slow-every", type=float, default=2.0, help="sidecar: seconds between disk walk, temperature, frequency")
    ap.add_argument("--max-files", type=int, default=20000, help="largest database directory (entries) that gets a disk walk")
    ap.add_argument("--skip", action="append", help="do not attach when this text occurs in command line, cwd, OUT or study folder (repeatable; also skip.txt)")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-list", action="store_true")
    ap.add_argument("--max-seconds", type=float, default=0.0)
    a = ap.parse_args()
    w = Watcher(a)
    if a.dry_list:
        roots, skipped = w.poll(dry=True)
        print(f"WATCH dry-list cores={a.cores}: {len(roots)} to attach, {len(skipped)} pinned but left alone, {len(w.table.info)} processes read")
        for p in roots:
            args, cwd, env = cmdline_of(p), cwd_of(p), environ_of(p)
            st = start_epoch(p, w.btime)
            folder, sd, why = derive_out(p, args, cwd, env, a.outroot, int(st or 0), time.strftime("%Y-%m-%d", time.localtime(st or time.time())))
            dbdir, note = derive_dbdir(args, env, a.max_files)
            print(f"ATTACH pid={p} comm={comm_of(p)} age_s={time.time() - (st or time.time()):.0f} out={folder}/{int(st or 0)}-{p}.jsonl ({why}) dbdir={dbdir} ({note}) study={sd} cmd={' '.join(args)[:160]}")
        for p, why in skipped:
            print(f"SKIP   pid={p} comm={comm_of(p)} reason={why} cmd={' '.join(cmdline_of(p))[:100]}")
        return 0
    if a.cpu in rs.FORBIDDEN_CPUS and not a.force:
        sys.exit(f"resource_watch: core {a.cpu} is the user's or the timed pair's (CORES.md); pass another --cpu or --force")
    try:
        os.sched_setaffinity(0, {a.cpu})
    except OSError as e:
        sys.exit(f"resource_watch: cannot pin to core {a.cpu}: {e}")
    try:
        os.setpriority(os.PRIO_PROCESS, 0, 10)
    except OSError:
        pass
    w.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
