#!/usr/bin/env python3
"""Durability audit of the MMDBBench engines: does an acknowledged commit reach stable storage?

README (read this first).

WHAT IT ANSWERS. For one engine at its pinned version and one configuration (a variant), it runs
1,000 single-row autocommit inserts from ONE writer and counts the durability system calls of the
engine process while they run: fsync, fdatasync, sync_file_range, msync, syncfs, sync, and every
write() to a file that was opened with O_DSYNC or O_SYNC. The ratio "durability calls per commit"
is the evidence for the class `strict` (an acknowledged commit is on stable storage before the
acknowledgement): about 1 or more is strict, near 0 means no sync happens at commit, and a ratio
strictly between needs an explanation (grouping or a delay). The write-up is docs/durability-audit.md.

WHAT IT IS NOT. It is a counting audit. Nothing in it is a timing: strace slows every system call, no
latency is recorded, and the host is shared with its owner. It cannot see a sync that an engine does
through io_uring, nor tell an fsync of the log from one of another file except by the per-file
histogram that it prints (the idle window gives the background rate to compare with). It does not
show that the disk obeyed the flush.

HOW. `uv run python audit.py run <engine> [--variant V ...]`. Served engines run NATIVELY as the
invoking user: the pinned image is extracted once with `docker create` plus `docker export` into
~/build-scratch/durability-audit/<engine>/rootfs and started inside a bubblewrap user namespace
(`bwrap`: no root, no sudo, the host network), under `strace -f` of the same user. The container
runtime never runs the engine, so no root-owned process has to be traced. Embedded engines run as a
Python process (`probes.py`) under the same `strace -f`. Everything runs under `nice -n 10` on cores
4-11 only. The data of every run is on disk under ~/build-scratch (never tmpfs); the script refuses
to start when the data directory is on tmpfs.

OUTPUT. One JSON file per (engine, variant) under results/, with the read-back values, the counts in
three windows (idle before, the 1,000 inserts, 2 seconds after), the per-file histogram of the
synced files, the ratio and a verdict. The raw strace logs stay in the scratch directory (large).

FILES. audit.py (this file: strace parser, windows, verdict, server and embedded runners),
engines.py (the registry: image pin, how each server is started, the variants), probes.py (the
client side per engine: setup, read-back, the insert loop), and ../test_durability_audit.py
(offline tests of the parser and the verdict).

CHECKS. `compile(src, name, "exec")`, then `uv run --with pyflakes python -m pyflakes audit.py
engines.py probes.py`, then `pytest` in experiments/.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # experiments/, for hostjob
from hostjob import JOB_LABEL  # noqa: E402  the label of a host job's containers (humem-ops#971)

RESULTS = HERE / "results"
SCRATCH = Path(os.environ.get("DURABILITY_AUDIT_SCRATCH", str(Path.home() / "build-scratch" / "durability-audit")))

DUR = ("fsync", "fdatasync", "sync_file_range", "msync", "syncfs", "sync")
OPENS = ("open", "openat", "openat2")
WRITES = ("write", "pwrite64", "writev", "pwritev", "pwritev2")
TRACE = ",".join(DUR + OPENS + WRITES)
N_COMMITS = 1000
IDLE_S = 3.0
POST_S = 2.0

# ---------------------------------------------------------------------------------------------
# strace parsing (pure functions, tested offline)
# ---------------------------------------------------------------------------------------------
_LINE = re.compile(r"^(?P<pid>\d+)\s+(?P<ts>\d+\.\d+)\s+(?P<body>.*)$")
_CALL = re.compile(r"^(?P<name>[a-z_0-9]+)\((?P<args>.*)$")
_RESUMED = re.compile(r"^<\.\.\. (?P<name>[a-z_0-9]+) resumed>")
_FD = re.compile(r"^(\d+)<([^>]*)>")
_QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"')
_DSYNC = re.compile(r"\bO_(?:D)?SYNC\b")
_RET = re.compile(r"\)\s+=\s+(-?\d+|\?)(?:<([^>]*)>)?")


def parse_line(line: str):
    """One `strace -f -ttt -y` line to a dict, or None for a line that is not a call.

    Keys: kind ("call" or "resumed"), pid, ts, name, path (the -y path of the first fd argument, or
    the path of an open), dsync (an open with O_DSYNC or O_SYNC), ret (int, or None while the call
    is unfinished).
    """
    m = _LINE.match(line.rstrip("\n"))
    if not m:
        return None
    pid, ts, body = int(m["pid"]), float(m["ts"]), m["body"]
    r = _RESUMED.match(body)
    if r:
        rm = _RET.search(body)
        ret = None if not rm or rm[1] == "?" else int(rm[1])
        return {"kind": "resumed", "pid": pid, "ts": ts, "name": r["name"], "ret": ret, "path": None, "dsync": False}
    c = _CALL.match(body)
    if not c:
        return None
    name, args = c["name"], c["args"]
    unfinished = "<unfinished ...>" in args
    rm = None if unfinished else _RET.search(args)
    ret = int(rm[1]) if rm and rm[1] != "?" else None
    path = None
    dsync = False
    if name in OPENS:
        q = _QUOTED.search(args)
        path = q[1] if q else None
        if rm and rm[2]:
            path = rm[2]
        elif path and not path.startswith("/") and name != "open":
            d = _FD.match(args.split(",")[0].strip())
            if d:
                path = d[2].rstrip("/") + "/" + path
        dsync = bool(_DSYNC.search(args))
    else:
        f = _FD.match(args.strip())
        path = f[2] if f else None
    return {"kind": "call", "pid": pid, "ts": ts, "name": name, "path": path, "dsync": dsync, "ret": ret}


def norm_path(p):
    """Collapse digit runs so log segments group: pg_wal/000000010000000000000003 -> pg_wal/N."""
    if not p:
        return "?"
    return re.sub(r"\d+", "N", p)


def summarize(lines, windows):
    """Count durability calls per window.

    `windows` is a list of (name, t0, t1) in epoch seconds. Returns {name: {...}} with per-syscall
    counts, the per-file histogram of synced files (digits collapsed), the number of opens with
    O_DSYNC or O_SYNC and the number of writes to files so opened (every such write is a sync).
    A call split into `<unfinished ...>` and `resumed` is counted once, at its start.
    """
    dsync_paths: set = set()
    out = {
        w[0]: {
            "counts": collections.Counter(),
            "paths": collections.defaultdict(collections.Counter),
            "dsync_opens": 0,
            "dsync_writes": 0,
            "dsync_paths": collections.Counter(),
        }
        for w in windows
    }
    for line in lines:
        ev = parse_line(line)
        if ev is None or ev["kind"] != "call":
            continue
        name, ts, path = ev["name"], ev["ts"], ev["path"]
        if name in OPENS and ev["dsync"] and path:
            dsync_paths.add(path)
        for wname, t0, t1 in windows:
            if not (t0 <= ts <= t1):
                continue
            w = out[wname]
            if name in DUR:
                w["counts"][name] += 1
                w["paths"][norm_path(path)][name] += 1
            elif name in OPENS and ev["dsync"]:
                w["dsync_opens"] += 1
            elif name in WRITES and path in dsync_paths:
                w["dsync_writes"] += 1
                w["dsync_paths"][norm_path(path)] += 1
    res = {}
    for wname, w in out.items():
        res[wname] = {
            "counts": dict(w["counts"]),
            "total_sync_calls": sum(w["counts"].values()) + w["dsync_writes"],
            "dsync_opens": w["dsync_opens"],
            "dsync_writes": w["dsync_writes"],
            "synced_files": {
                p: dict(c) for p, c in sorted(w["paths"].items(), key=lambda kv: -sum(kv[1].values()))[:12]
            },
            "dsync_files": dict(w["dsync_paths"].most_common(6)),
        }
    return res


def verdict(per_commit, idle_per_s=0.0, duration_s=0.0, post_calls=0, n=N_COMMITS):
    """Words for a ratio. `per_commit` is durability calls in the insert window divided by commits.

    Below 0.05: no durability call at commit. 0.95 or more after removing the idle background rate:
    at least one per commit. In between: grouping or a delay, which the doc must explain.
    """
    bg = idle_per_s * duration_s / n if n else 0.0
    net = max(per_commit - bg, 0.0)
    if per_commit < 0.05:
        v = "none: no durability call at commit"
    elif net >= 0.95:
        v = "at least one per commit"
    else:
        v = "fewer than one per commit: grouping or a delay (explain)"
    return {
        "per_commit": round(per_commit, 3),
        "background_per_commit": round(bg, 3),
        "net_per_commit": round(net, 3),
        "reading": v,
        "calls_in_the_2s_after_the_last_commit": post_calls,
    }


# ---------------------------------------------------------------------------------------------
# host checks and process helpers
# ---------------------------------------------------------------------------------------------
def host_facts():
    def rd(p):
        try:
            return Path(p).read_text().strip()
        except OSError as e:
            return f"unreadable: {e.__class__.__name__}"

    docker = subprocess.run(["docker", "info", "--format", "{{json .SecurityOptions}}"], capture_output=True, text=True)
    return {
        "date_utc": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()),
        "kernel": os.uname().release,
        "ptrace_scope": rd("/proc/sys/kernel/yama/ptrace_scope"),
        "perf_event_paranoid": rd("/proc/sys/kernel/perf_event_paranoid"),
        "uid": os.getuid(),
        "docker_security_options": docker.stdout.strip() or docker.stderr.strip()[:200],
        "strace": subprocess.run(["strace", "-V"], capture_output=True, text=True).stdout.splitlines()[0],
        "bwrap": subprocess.run(["bwrap", "--version"], capture_output=True, text=True).stdout.strip(),
    }


def fs_type(path):
    return subprocess.run(["stat", "-f", "-c", "%T", str(path)], capture_output=True, text=True).stdout.strip()


def descendants(root):
    """All descendants of root pid, from the parent links in /proc (no name matching)."""
    parent = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                stat = Path(f"/proc/{d}/stat").read_text()
                parent[int(d)] = int(stat.rsplit(")", 1)[1].split()[1])
            except (OSError, ValueError, IndexError):
                pass
    found, frontier = [], [root]
    while frontier:
        cur = frontier.pop()
        for pid, pp in parent.items():
            if pp == cur and pid not in found:
                found.append(pid)
                frontier.append(pid)
    return found


def _comm(pid):
    try:
        return Path(f"/proc/{pid}/comm").read_text().strip()
    except OSError:
        return ""


def wait_port(port, timeout, proc=None):
    end = time.time() + timeout
    while time.time() < end:
        if proc is not None and proc.poll() is not None:
            return False
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return True
        except OSError:
            time.sleep(0.5)
    return False


def traced(argv, log):
    return [
        "nice",
        "-n",
        "10",
        "taskset",
        "-c",
        "4-11",
        "strace",
        "-f",
        "-ttt",
        "-y",
        "-qq",
        "-o",
        str(log),
        "-e",
        f"trace={TRACE}",
        *argv,
    ]


def stop_tree(proc, grace=90.0):
    """Stop what this run started: SIGTERM to the descendant pids of its strace (not strace, not bwrap), then SIGKILL of survivors."""
    for p in [p for p in descendants(proc.pid) if _comm(p) not in ("strace", "bwrap")]:
        try:
            os.kill(p, signal.SIGTERM)
        except OSError:
            pass
    try:
        proc.wait(timeout=grace)
        return
    except subprocess.TimeoutExpired:
        pass
    for p in descendants(proc.pid):
        try:
            os.kill(p, signal.SIGKILL)
        except OSError:
            pass
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        os.kill(proc.pid, signal.SIGKILL)


def ensure_rootfs(base, image):
    """Extract the pinned image once. `docker create` and `docker export` only read the image."""
    rootfs = base / "rootfs"
    marker = base / "rootfs.image"
    if rootfs.exists() and marker.exists() and marker.read_text().strip() == image:
        return rootfs
    if rootfs.exists():
        raise SystemExit(f"{rootfs} exists for another image; remove it by hand")
    rootfs.mkdir(parents=True)
    cid = subprocess.run(
        ["docker", "create", *JOB_LABEL, image], capture_output=True, text=True, check=True
    ).stdout.strip()
    try:
        exp = subprocess.Popen(["docker", "export", cid], stdout=subprocess.PIPE)
        subprocess.run(["tar", "-x", "-C", str(rootfs), "--no-same-owner"], stdin=exp.stdout, check=False)
        exp.wait()
    finally:
        subprocess.run(["docker", "rm", "-v", cid], capture_output=True)
    marker.write_text(image + "\n")
    return rootfs


def bwrap_argv(spec, base, inner, env=None):
    rootfs = base / "rootfs"
    a = [
        "bwrap",
        "--unshare-user",
        "--uid",
        str(spec.get("uid", 0)),
        "--gid",
        str(spec.get("gid", 0)),
        "--bind",
        str(rootfs),
        "/",
        "--dev",
        "/dev",
        "--proc",
        "/proc",
        "--ro-bind",
        "/sys",
        "/sys",
        "--bind",
        str(base / "tmp"),
        "/tmp",
    ]
    for host_sub, cont in spec.get("mounts", []):
        (base / host_sub).mkdir(parents=True, exist_ok=True)
        (rootfs / cont.lstrip("/")).mkdir(parents=True, exist_ok=True)
        a += ["--bind", str(base / host_sub), cont]
    a += ["--die-with-parent", "--chdir", spec.get("cwd", "/"), "--clearenv"]
    default_env = {
        "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
        "HOME": "/tmp",
        "LANG": "C.UTF-8",
    }
    for k, v in {**default_env, **spec.get("env", {}), **(env or {})}.items():
        a += ["--setenv", k, v]
    return a + list(inner)


def fresh_dirs(base):
    for sub in ("data", "tmp"):
        d = (base / sub).resolve()
        assert d.parent == base.resolve() and base.resolve().is_relative_to(SCRATCH.resolve()), d
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    (base / "logs").mkdir(exist_ok=True)


def probe_cmd(engine, variant, pkgs, out, extra, python="3.12"):
    cmd = ["uv", "run", "--no-project", "--python", python]
    for p in pkgs:
        cmd += ["--with", p]
    return cmd + [
        "python",
        "-I",
        str(HERE / "probes.py"),
        engine,
        variant,
        "--out",
        str(out),
        "--n",
        str(N_COMMITS),
        "--idle",
        str(IDLE_S),
        "--post",
        str(POST_S),
        *extra,
    ]


# ---------------------------------------------------------------------------------------------
# runners
# ---------------------------------------------------------------------------------------------
def finish(res, log, probe_out, n):
    w, idle = probe_out["window"], probe_out["idle"]
    wins = [("idle", idle[0], idle[1]), ("commits", w[0], w[1]), ("post", w[1], w[1] + POST_S)]
    with open(log, errors="replace") as fh:
        summ = summarize(fh, wins)
    dur = max(w[1] - w[0], 1e-9)
    idle_dur = max(idle[1] - idle[0], 1e-9)
    commits = summ["commits"]["total_sync_calls"]
    res["windows"] = summ
    res["n_commits"] = n
    res["calls_per_commit"] = round(commits / n, 3)
    res["verdict"] = verdict(
        commits / n, summ["idle"]["total_sync_calls"] / idle_dur, dur, summ["post"]["total_sync_calls"], n
    )
    res["probe"] = {k: v for k, v in probe_out.items() if k not in ("window", "idle")}
    return res


def run_server(reg, engine, variant):
    spec = reg.SERVERS[engine]
    base = SCRATCH / engine
    base.mkdir(parents=True, exist_ok=True)
    ensure_rootfs(base, spec["image"])
    fresh_dirs(base)
    assert fs_type(base) != "tmpfs", "data directory is on tmpfs"
    res = {
        "engine": engine,
        "variant": variant["name"],
        "class": variant["cls"],
        "how_set": variant["how"],
        "image": spec["image"],
        "version_pinned": spec["version"],
        "deployment": "server, native under bwrap",
        "fs_type_of_data": fs_type(base),
        "host": host_facts(),
    }
    if spec.get("prep"):
        spec["prep"](base, variant)
    for inner in spec["pre"](spec, variant) if spec.get("pre") else []:
        r = subprocess.run(bwrap_argv(spec, base, inner), capture_output=True, text=True)
        if r.returncode:
            res["error"] = f"setup command failed {inner[:2]}: " + (r.stderr or r.stdout)[-400:]
            return res
    log = base / "logs" / f"strace-{variant['name']}.log"
    server_out = base / "logs" / f"server-{variant['name']}.out"
    with open(server_out, "w") as so:
        venv = spec["env_variant"](variant) if spec.get("env_variant") else None
        proc = subprocess.Popen(
            traced(bwrap_argv(spec, base, spec["cmd"](spec, variant), venv), log),
            stdout=so,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    try:
        if not wait_port(spec["port"], spec.get("ready_timeout", 240), proc):
            res["error"] = (
                "server did not open its port; tail of its output: " + server_out.read_text(errors="replace")[-600:]
            )
            return res
        out = base / "logs" / f"probe-{variant['name']}.json"
        extra = ["--port", str(spec["port"]), "--server-out", str(server_out), *variant.get("probe_args", [])]
        r = subprocess.run(
            probe_cmd(engine, variant["name"], spec["pkgs"], out, extra, spec.get("python", "3.12")),
            capture_output=True,
            text=True,
            timeout=1800,
        )
        if r.returncode or not out.exists():
            res["error"] = "probe failed: " + (r.stderr or r.stdout)[-800:]
            return res
        probe_out = json.loads(out.read_text())
        time.sleep(POST_S + 1)
    finally:
        stop_tree(proc)
    res["server_log_tail"] = server_out.read_text(errors="replace")[-1200:]
    return finish(res, log, probe_out, N_COMMITS)


def run_embedded(reg, engine, variant):
    spec = reg.EMBEDDED[engine]
    base = SCRATCH / engine
    base.mkdir(parents=True, exist_ok=True)
    fresh_dirs(base)
    assert fs_type(base) != "tmpfs", "data directory is on tmpfs"
    res = {
        "engine": engine,
        "variant": variant["name"],
        "class": variant["cls"],
        "how_set": variant["how"],
        "version_pinned": spec["version"],
        "deployment": "embedded, python process under strace",
        "fs_type_of_data": fs_type(base),
        "host": host_facts(),
    }
    log = base / "logs" / f"strace-{variant['name']}.log"
    out = base / "logs" / f"probe-{variant['name']}.json"
    extra = ["--data", str(base / "data"), *variant.get("probe_args", [])]
    env = {**os.environ, **variant.get("env", {})}
    r = subprocess.run(
        traced(probe_cmd(engine, variant["name"], spec["pkgs"], out, extra, spec.get("python", "3.12")), log),
        capture_output=True,
        text=True,
        env=env,
        timeout=1800,
    )
    if r.returncode or not out.exists():
        res["error"] = "probe failed: " + (r.stderr or r.stdout)[-800:]
        return res
    return finish(res, log, json.loads(out.read_text()), N_COMMITS)


def main(argv=None):
    sys.path.insert(0, str(HERE))
    import engines as reg

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("run", help="run one engine (all variants, or the named ones)")
    rp.add_argument("engine")
    rp.add_argument("--variant", action="append")
    sub.add_parser("list", help="list engines and variants")
    sub.add_parser("host", help="print the host facts")
    a = ap.parse_args(argv)
    if a.cmd == "host":
        print(json.dumps(host_facts(), indent=2))
        return 0
    allspecs = {**reg.SERVERS, **reg.EMBEDDED}
    if a.cmd == "list":
        for k, s in allspecs.items():
            print(k, [v["name"] for v in s["variants"]])
        return 0
    spec = allspecs[a.engine]
    RESULTS.mkdir(exist_ok=True)
    rc = 0
    for v in spec["variants"]:
        if a.variant and v["name"] not in a.variant:
            continue
        fn = run_server if a.engine in reg.SERVERS else run_embedded
        res = fn(reg, a.engine, v)
        text = json.dumps(res, indent=1, sort_keys=True) + "\n"
        text = text.replace(str(SCRATCH), "<scratch>").replace(str(Path.home()), "~")
        (RESULTS / f"{a.engine}__{v['name']}.json").write_text(text)
        print(
            a.engine,
            v["name"],
            res.get("calls_per_commit"),
            res.get("verdict", {}).get("reading"),
            res.get("error", ""),
            flush=True,
        )
        rc |= 1 if res.get("error") else 0
    return rc


if __name__ == "__main__":
    sys.exit(main())
