#!/usr/bin/env python3
"""REMOVE WHEN: the mini resource-profile variant (MINI-PLAN.md) is deployed and moved into tools/, or dropped.

resource_watch_docker.py [--cores 0-11] [--interval 5] [--outroot DIR] [--cpu 19] [--once | --dry-list] [--skip SUBSTR ...]

The mini's attach-by-discovery watcher (the laptop's resource_watch.py cannot work there: DBBench engines run in docker containers whose processes are root-only for
/proc/PID/{io,smaps_rollup,environ,cwd}). It lists the cgroup scopes of the containers, takes every container whose cpuset is a non-empty subset of --cores (default
0-11, the paper pass's cpuset), identifies it ONCE, and starts resource_cgroup_sidecar.py on its cgroup (the sidecar ends by itself when the container's cgroup empties).

Discovery costs one directory listing per poll (default 5 s) and, per NEW matching container, one `cat cpuset.cpus.effective` and one `docker inspect` (a go binary,
about 20 ms, on the watcher's own core 19 because the child inherits the affinity; the daemon side is the daemon's usual work for a read). It never calls `docker ps`.
No signal is sent to any container or process of the harness; the only signals go to the watcher's own sidecars on shutdown. Nothing is written to a container's cgroup.

Identification (what the harness gives us, read 2026-11-06 on the mini): container name `cli-<run_id>` (the lane's client, and the engine when embedded), `srv-<run_id>`
(a served engine), `<sidecar-name>-<run_id with dashes>` (a compose-style side container); run_id = `<lane>_<backend>_<workload>_<scale>_r<rep>[suffix]`. Labels
`dbbench=1` and `dbbench.runner=<pid of runner.py>` (`runner.RUNNER_LABELS`). The runner's command line (`--lanes l3d --scale deep10m --backends ... --workloads ...
--reps 5 --only-reps 3 --results-file ...`) and its ancestors (`bash qC22.sh`, `bash reorder_2611.sh`) name the study and the stage: read from /proc/<pid>/cmdline, which
the user can read for his own processes. A container without the `dbbench=1` label is skipped (override: --label '').

Where the profile goes: ALWAYS under --outroot (default ~/resource-profile/out), never in the harness's result folders (the mini's git tree must stay clean: a dirty tree
aborts queue scripts) :  <outroot>/<stage>/<run_id>/<role>-<cid12>.jsonl   with role cli, srv or sc. Next to it: .summary (CGSIDECAR line), .csv, .err, .watch.json.
`<outroot>/watch.jsonl` is the registry (attach, end, heartbeat every 10 min with the watcher's own CPU, stop). The harness rows are joined by run_id (and the epoch
bracket). A --outroot inside a `benchmarks/experiments` tree is refused.

Database directory: none by default (the databases are inside the containers). `--dbdir-from-mounts PREFIX` walks the first RW bind mount whose source starts with PREFIX.

Placement and safety: pins ITSELF to --cpu (default 19, an E-core), nice 10, refuses any core in --cores unless --force; the unit file example adds CPUQuota and MemoryMax.
--dry-list: one poll, prints what it would attach and skip, starts nothing, writes nothing (it still runs `docker inspect` for matching containers: read-only).
--once: attach to what exists now, wait for those sidecars, exit. --max-seconds N: stop after N s.
Test hooks (laptop, no docker): --scope-glob GLOB selects other cgroup scopes (e.g. a transient `systemd-run --user --scope` unit) and --identify scopename takes the name
from the scope's unit name, with --fake-runner PID standing for the `dbbench.runner` label. Standard library only: `python3 -I resource_watch_docker.py ...`.
"""
import argparse, glob, json, os, re, signal, subprocess, sys, time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import resource_sidecar as rs               # parse_cpulist, rd (not modified)
import resource_cgroup_sidecar as rcs       # cg_cpus, summarize, populated

HZ = os.sysconf("SC_CLK_TCK")
DOCKER_SCOPE = re.compile(r"^docker-([0-9a-f]{64})\.scope$")
STAGE_RE = re.compile(r"^q[A-Z]+\d+\.sh$")
INSPECT_FORMAT = ('{"id":"{{.Id}}","name":"{{.Name}}","labels":{{json .Config.Labels}},"cpuset":"{{.HostConfig.CpusetCpus}}","created":"{{.Created}}",'
                  '"pid":{{.State.Pid}},"memory":{{.HostConfig.Memory}},"mounts":{{json .Mounts}}}')


def list_scopes(pattern):
    """{scope directory name: path} for the glob pattern (sorted)."""
    return {os.path.basename(p): p for p in sorted(glob.glob(pattern)) if os.path.isdir(p)}


def parse_inspect(text):
    """The compact `docker inspect --format INSPECT_FORMAT` output -> dict(id, name (no slash), labels, cpuset, created_epoch, pid, memory, mounts) or None."""
    try:
        d = json.loads(text)
    except ValueError:
        return None
    d["name"] = d.get("name", "").lstrip("/")
    d["labels"] = d.get("labels") or {}
    d["mounts"] = d.get("mounts") or []
    try:
        d["created_epoch"] = datetime.fromisoformat(re.sub(r"(\.\d{6})\d*Z$", r"\1+00:00", d["created"]).replace("Z", "+00:00")).timestamp()
    except (KeyError, ValueError):
        d["created_epoch"] = None
    return d


def docker_inspect(cid):
    try:
        r = subprocess.run(["docker", "inspect", "--format", INSPECT_FORMAT, cid], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_inspect(r.stdout) if r.returncode == 0 else None


def split_name(name):
    """(role, run_id, rep) from a harness container name. cli-/srv- are exact; any other name is a side container (role sc, run_id = the name)."""
    role, rid = "sc", name
    for pre, r in (("cli-", "cli"), ("srv-", "srv")):
        if name.startswith(pre):
            role, rid = r, name[len(pre):]
            break
    m = re.search(r"_r(\d+)(?:_[A-Za-z0-9]+)?$", rid)
    return role, rid, int(m.group(1)) if m else None


def parse_runner_args(args):
    """The part of a `runner.py ...` command line that names the study: lanes, scale, backends, workloads, tier, reps, only-reps, results-file, driver."""
    out = {}
    keys = ("lanes", "scale", "backends", "workloads", "tier", "reps", "only-reps", "results-file", "driver", "driver-out-dir")
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith("--") and a[2:] in keys:
            vals = []
            j = i + 1
            while j < len(args) and not args[j].startswith("--"):
                vals.append(args[j])
                j += 1
            out[a[2:]] = " ".join(vals)
            i = j
        else:
            i += 1
    return out


def stage_from_chain(chain):
    """First `qXX99.sh` named in the command lines of a process and its ancestors (a list of argv lists, nearest first); None when there is none."""
    for argv in chain:
        for a in argv:
            b = os.path.basename(a)
            if STAGE_RE.match(b):
                return b[:-3]
    return None


def read_cmdline(pid):
    return [x for x in (rs.rd(f"/proc/{pid}/cmdline") or "").split("\0") if x]


def ppid_of(pid):
    s = rs.rd(f"/proc/{pid}/stat") or ""
    try:
        return int(s[s.rindex(")") + 2:].split()[1])
    except (ValueError, IndexError):
        return 0


def ancestry(pid, limit=12):
    """argv lists of pid and its ancestors, nearest first (stops at pid 1)."""
    chain, seen = [], set()
    while pid > 1 and pid not in seen and len(chain) < limit:
        seen.add(pid)
        argv = read_cmdline(pid)
        if argv:
            chain.append(argv)
        pid = ppid_of(pid)
    return chain


def identify(info, cmdline=read_cmdline, ancestry_fn=ancestry):
    """info (parse_inspect result) -> identity dict: role, run_id, rep, stage, runner_pid, runner (parsed args), reason. Pure given its two readers."""
    role, rid, rep = split_name(info["name"])
    rp = info["labels"].get("dbbench.runner")
    ident = {"name": info["name"], "role": role, "run_id": rid, "rep": rep, "runner_pid": int(rp) if rp and str(rp).isdigit() else None, "stage": None, "runner": {}}
    if ident["runner_pid"]:
        argv = cmdline(ident["runner_pid"])
        ident["runner"] = parse_runner_args(argv)
        ident["stage"] = stage_from_chain(ancestry_fn(ident["runner_pid"]))
    return ident


def safe(s):
    return re.sub(r"[^A-Za-z0-9._-]", "_", s)[:120] or "x"


def derive_out(outroot, ident, cid):
    """Output stem (no extension): <outroot>/<stage>/<run_id>/<role>-<cid12>. Refuses an outroot inside a benchmarks/experiments tree."""
    if "/benchmarks/experiments" in os.path.abspath(outroot) + "/":
        raise ValueError(f"outroot {outroot} is inside the harness tree")
    return os.path.join(outroot, safe(ident.get("stage") or "nostage"), safe(ident["run_id"]), f"{ident['role']}-{cid[:12]}")


def pick_dbdir(info, prefix):
    if not prefix:
        return None
    for m in info.get("mounts", []):
        src = m.get("Source", "")
        if m.get("Type") == "bind" and m.get("RW") and src.startswith(prefix) and os.path.isdir(src):
            return src
    return None


def discover(scopes, scope_cpus, cores, seen, skips=(), pattern=DOCKER_SCOPE):
    """Pure. scopes: {scope name: path}; scope_cpus: name -> list of cpus (read once per new scope by the caller via a function);
    returns (candidates [names], skipped [(name, reason)]). A scope is a candidate when it has the docker form, was not seen, and its cpuset is a non-empty subset of cores."""
    cores = frozenset(cores)
    cand, skipped = [], []
    for name in sorted(scopes):
        if name in seen or not pattern.match(name):
            continue
        cpus = frozenset(scope_cpus(name))
        if not cpus:
            skipped.append((name, "cpuset unknown or empty"))
        elif not cpus <= cores:
            skipped.append((name, f"cpuset {sorted(cpus)[0]}-{sorted(cpus)[-1]} is not inside the timed cores"))
        else:
            cand.append(name)
    return cand, skipped


def label_ok(labels, want):
    """want 'key=value' (or 'key' = present); '' accepts everything."""
    if not want:
        return True
    k, eq, v = want.partition("=")
    return k in labels and (not eq or str(labels[k]) == v)


def skip_hit(skips, *texts):
    hay = " ".join(t for t in texts if t)
    return next((s for s in skips if s and s in hay), None)


class Watcher:
    def __init__(self, a):
        self.a = a
        self.cores = rs.parse_cpulist(a.cores)
        self.pattern = re.compile(r".*\.scope$") if a.identify == "scopename" else DOCKER_SCOPE
        self.seen = set()     # scope names already looked at (attached or rejected): a container's scope is looked at once
        self.live = {}        # scope name -> record of a running sidecar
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

    def info_for(self, name, path):
        if self.a.identify == "scopename":
            base = name[:-len(".scope")]
            labels = {"dbbench": "1"}
            if self.a.fake_runner:
                labels["dbbench.runner"] = str(self.a.fake_runner)
            return {"id": base, "name": base, "labels": labels, "cpuset": "", "created_epoch": None, "pid": 0, "mounts": []}
        m = DOCKER_SCOPE.match(name)
        return docker_inspect(m.group(1)) if m else None

    def poll(self, dry=False):
        scopes = list_scopes(self.a.scope_glob)
        for gone in [n for n in self.seen if n not in scopes]:
            self.seen.discard(gone)   # the container is gone: bounded memory
        cand, skipped = discover(scopes, lambda n: rcs.cg_cpus(scopes[n]), self.cores, self.seen | set(self.live), self.skips(), self.pattern)
        plan, rejected = [], list(skipped)
        for name in cand:
            info = self.info_for(name, scopes[name])
            if info is None:
                rejected.append((name, "docker inspect failed"))
                if not dry:
                    self.seen.add(name)
                continue
            if not label_ok(info["labels"], self.a.label):
                rejected.append((name, f"label {self.a.label} missing ({info['name']})"))
                if not dry:
                    self.seen.add(name)
                continue
            ident = identify(info)
            hit = skip_hit(self.skips(), info["name"], json.dumps(ident["runner"]), ident.get("stage") or "")
            if hit:
                rejected.append((name, f"skip pattern '{hit}' ({info['name']})"))
                if not dry:
                    self.seen.add(name)
                continue
            plan.append((name, scopes[name], info, ident))
        if not dry:
            for name, path, info, ident in plan:
                self.attach(name, path, info, ident)
            for n, why in skipped:
                if not why.startswith("cpuset unknown"):
                    self.seen.add(n)   # a cpuset that is outside the timed cores never changes for a container; an empty answer may be a scope that is still being filled
        return plan, rejected

    def attach(self, name, path, info, ident):
        a = self.a
        stem = derive_out(a.outroot, ident, info["id"])
        os.makedirs(os.path.dirname(stem), exist_ok=True)
        cmd = [sys.executable, "-I", os.path.join(HERE, "resource_cgroup_sidecar.py"), path, "--out", stem + ".jsonl", "--interval", str(a.sidecar_interval),
               "--cpu", str(a.cpu), "--cores", a.cores, "--slow-every", str(a.slow_every)]
        dbdir = pick_dbdir(info, a.dbdir_from_mounts)
        if dbdir:
            cmd += ["--dbdir", dbdir]
        if a.force:
            cmd += ["--force"]
        err = open(stem + ".err", "w")
        try:
            sc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err, start_new_session=True, cwd="/")
        finally:
            err.close()
        self.seen.add(name)   # looked at once: the scope may outlive its sidecar (an exited, not yet removed container)
        rec = {"sc": sc, "stem": stem, "attach": time.time(), "ident": ident, "cid": info["id"], "created": info.get("created_epoch"), "dbdir": dbdir, "path": path}
        self.live[name] = rec
        meta = {k: v for k, v in rec.items() if k != "sc"}
        meta.update(jsonl=stem + ".jsonl", scope=name, cmd=" ".join(cmd), late_s=None if not info.get("created_epoch") else round(rec["attach"] - info["created_epoch"], 1), cores=a.cores,
                   attach_epoch=meta.pop("attach"), created_epoch=meta.pop("created"))
        with open(stem + ".watch.json", "w") as f:
            json.dump(meta, f, indent=1)
        self.reg(event="attach", scope=name, cid=info["id"][:12], name=info["name"], role=ident["role"], run_id=ident["run_id"], rep=ident["rep"], stage=ident["stage"],
                 runner_pid=ident["runner_pid"], created_epoch=info.get("created_epoch"), attach_epoch=rec["attach"], jsonl=stem + ".jsonl")

    def reap(self):
        for name in [n for n, r in self.live.items() if r["sc"].poll() is not None]:
            self.finish(name)

    def finish(self, name):
        r = self.live.pop(name)
        stem = r["stem"]
        end = {}
        try:
            with open(stem + ".jsonl", "rb") as f:
                f.seek(0, 2)
                f.seek(max(0, f.tell() - 16384))
                lines = [l for l in f.read().decode(errors="replace").splitlines() if l.strip()]
            end = json.loads(lines[-1]) if lines else {}
        except (OSError, ValueError):
            pass
        end_epoch = end.get("t") if end.get("type") == "end" else time.time()
        summary = ""
        try:
            if os.path.getsize(stem + ".jsonl") > 0:
                summary = rcs.summarize(stem + ".jsonl", stem + ".csv")
        except Exception as e:   # a summary failure must not stop the watcher
            summary = f"CGSIDECAR summary failed: {e!r}"
        with open(stem + ".summary", "w") as f:
            f.write(summary + "\n")
        try:
            meta = json.load(open(stem + ".watch.json"))
            meta.update(end_epoch=end_epoch, sidecar_rc=r["sc"].returncode, end_reason=end.get("reason"))
            with open(stem + ".watch.json", "w") as f:
                json.dump(meta, f, indent=1)
        except (OSError, ValueError):
            pass
        self.reg(event="end", scope=name, cid=r["cid"][:12], run_id=r["ident"]["run_id"], role=r["ident"]["role"], stage=r["ident"]["stage"], end_epoch=end_epoch,
                 sidecar_rc=r["sc"].returncode, jsonl=stem + ".jsonl", summary=summary[:700])

    def self_cpu(self):
        t = os.times()
        return t.user + t.system

    def shutdown(self):
        for r in self.live.values():
            try:
                r["sc"].terminate()
            except OSError:
                pass
        deadline = time.time() + 15
        for name in list(self.live):
            try:
                self.live[name]["sc"].wait(timeout=max(0.1, deadline - time.time()))
            except subprocess.TimeoutExpired:
                self.live[name]["sc"].kill()
                self.live[name]["sc"].wait()
            self.finish(name)

    def run(self):
        a = self.a
        self.reg(event="start", pid=os.getpid(), cores=a.cores, poll_s=a.interval, cpu=a.cpu, scope_glob=a.scope_glob, skip_file=os.path.join(a.outroot, "skip.txt"), label=a.label)
        signal.signal(signal.SIGTERM, lambda *_: setattr(self, "stop", True))
        signal.signal(signal.SIGINT, lambda *_: setattr(self, "stop", True))
        beat = time.monotonic() + 600
        polls = 0
        while not self.stop:
            self.reap()
            self.poll()
            polls += 1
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
            end = time.monotonic() + a.interval
            while not self.stop and time.monotonic() < end:
                time.sleep(min(0.5, max(0.01, end - time.monotonic())))
        self.shutdown()
        el = time.monotonic() - self.t_start
        self.reg(event="stop", self_cpu_s=round(self.self_cpu(), 3), uptime_s=round(el, 1), self_cpu_pct_of_core=round(100 * self.self_cpu() / max(el, 1e-9), 3), polls=polls)
        print(f"WATCH-DOCKER stop polls={polls} uptime_s={el:.1f} self_cpu_s={self.self_cpu():.3f} self_cpu_pct_of_core={100 * self.self_cpu() / max(el, 1e-9):.3f}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cores", default=os.environ.get("WATCH_CORES", "0-11"), help="the timed cores (default 0-11: the paper pass's cpuset)")
    ap.add_argument("--interval", type=float, default=5.0, help="seconds between scope listings (default 5)")
    ap.add_argument("--outroot", default=os.path.expanduser("~/resource-profile/out"))
    ap.add_argument("--cpu", type=int, default=int(os.environ.get("SIDECAR_CPU", "19")), help="core for the watcher and its sidecars (default 19)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--sidecar-interval", type=float, default=1.0)
    ap.add_argument("--slow-every", type=float, default=2.0)
    ap.add_argument("--scope-glob", default="/sys/fs/cgroup/system.slice/docker-*.scope")
    ap.add_argument("--label", default="dbbench=1", help="only containers with this label (key=value); '' = any container")
    ap.add_argument("--identify", choices=("docker", "scopename"), default="docker")
    ap.add_argument("--fake-runner", type=int, help="test hook (--identify scopename): the pid standing for the dbbench.runner label")
    ap.add_argument("--dbdir-from-mounts", default="", help="walk the first RW bind mount whose source starts with this prefix (default: none)")
    ap.add_argument("--skip", action="append")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-list", action="store_true")
    ap.add_argument("--max-seconds", type=float, default=0.0)
    a = ap.parse_args()
    w = Watcher(a)
    if a.dry_list:
        plan, rejected = w.poll(dry=True)
        print(f"WATCH-DOCKER dry-list cores={a.cores}: {len(plan)} to attach, {len(rejected)} left alone")
        for name, path, info, ident in plan:
            try:
                stem = derive_out(a.outroot, ident, info["id"])
            except ValueError as e:
                stem = f"REFUSED ({e})"
            print(f"ATTACH scope={name[:24]} name={info['name']} role={ident['role']} run_id={ident['run_id']} rep={ident['rep']} stage={ident['stage']} runner={ident['runner_pid']} "
                  f"out={stem}.jsonl dbdir={pick_dbdir(info, a.dbdir_from_mounts)}")
        for name, why in rejected:
            print(f"SKIP   scope={name[:24]} reason={why}")
        return 0
    if a.cpu in w.cores and not a.force:
        sys.exit(f"resource_watch_docker: core {a.cpu} is one of the timed cores {a.cores}; pass another --cpu or --force")
    try:
        derive_out(a.outroot, {"stage": "x", "run_id": "x", "role": "cli"}, "0" * 12)
    except ValueError as e:
        sys.exit(f"resource_watch_docker: {e}")
    try:
        os.sched_setaffinity(0, {a.cpu})
    except OSError as e:
        sys.exit(f"resource_watch_docker: cannot pin to core {a.cpu}: {e}")
    try:
        os.setpriority(os.PRIO_PROCESS, 0, 10)
    except OSError:
        pass
    w.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
