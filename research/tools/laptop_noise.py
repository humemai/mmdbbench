#!/usr/bin/env python3
"""laptop_noise.py [--out FILE] [--every S]: log interference on the laptop, one JSON line per sample (2026-10-08).

Why: timed A/B rounds on the laptop must not include the user's own heavy use (video calls, builds, another session), and the user
should not have to announce it. Each sample (default every 5 s) records, per core group (P 0-3, E 4-7, E 8-11, LP 12-15):
  foreign: CPU (in cores) used by processes that are NOT benchmark work (benchmark work = java, python, pytest, docker, containerd,
           runc, dockerd, mvn, javac, uv, ninja, cc1plus, gcc, ld, their kernel threads, and the comparator servers in COMPARATOR_SERVERS), from /proc/<pid>/stat deltas;
  total:   CPU (in cores) used in that group by everything;
plus `camera` (any /dev/video* or ALSA capture device held open by a process), `pkg_c` (x86_pkg_temp), and `throttle`
(sum of core_throttle_count deltas over all cores since the last sample).
`noisy` is true when foreign CPU on any group exceeds 0.5 core, the camera or microphone is open, or the machine slept since the last sample (`slept_s`, from CLOCK_BOOTTIME minus CLOCK_MONOTONIC). Throttling is recorded but
not counted as noise here (our own heavy runs throttle too); ab.py already drops pairs whose arms differ in throttle.
tools/ab.py --noise FILE drops every A/B round whose [start, end] overlaps a noisy sample.
Collision detection (2026-10-23): `timed_trees` / `timed_roots` count the distinct busy process trees pinned inside the timed cores
(default 6,7; --timed 6,7 or $LAPTOP_TIMED_CPUS). 2026-10-23 a study that did not take the timed lock ran 3 hours on cores 6-7 beside the night
queue; benchmark processes are not "foreign", so nothing flagged it and all four studies were contaminated. A process counts when it is not a
kernel thread, its Cpus_allowed_list is a subset of the timed set, and it used more than --busy (default 0.05) core since the previous sample.
Its tree root is its nearest ancestor that is not pinned inside the set (docker: containerd-shim; a study: its run_ab.sh/run_one.sh bash).
Pinned processes below one root are ONE tree (a JMH harness and its forked JVMs, a `uv run` and its python, a study's parent and child),
two roots on the timed cores at once are a collision. When that root is a shared subreaper (systemd --user, init, tmux: setsid -f jobs are
re-parented to it) the pinned top itself is the root, so two detached jobs still count as two. `timed_trees` >= 2 makes tools/ab.py drop the round.
Known blind spot: two jobs started by the same live shell or driver share its root and count as one tree (the study's own concurrent children).
Opposite blind spot (2026-10-25): a study's server CONTAINER (root containerd-shim, not a descendant of the study) and its client (root: the study's shell) are two trees
although they are one study; the study declares the shim pid as `own_pids` in its rounds and ab.py (--own) does not count it (driver-hotpath ab2 round 0).
Second benchmark elsewhere (2026-10-23, overlap audit): java, mvn, docker and python count as benchmark work everywhere, so a SECOND benchmark on other
cores (a study on 10-11, a sweep on 4-5 while the timed lane is on 6-7) was never "foreign" either. `other_bench_cores` is the CPU (in cores) used by benchmark-class
processes (WORK below: java, python, docker CLI, mvn, javac, uv, gcc ..., the comparator servers; not the docker/containerd daemons, not session tools) running
OUTSIDE the timed cores that are not part of a timed tree (not a descendant of a timed root); `other_bench_roots` lists the heaviest as "comm(pid)=cores". tools/ab.py --noise
drops a round overlapping a sample with other_bench_cores > 0.5 (the foreign-CPU threshold) and prints the count. The `noisy` flag itself is unchanged (quiet_gate and the
quiet_build flag keep their meaning).
Sibling compare lanes (2026-12-05, humem-ops#767, the owner's decision): load pinned inside the cores of another ACCEPTED compare lane of the same host is not "other benchmark" for the scorers.
The sampler reads the lane table of the host profile the way the Worker does (worker.toml `[lanes]`: `accepted_compare_lanes` >= 2 accepts that many lanes of class compare, in the order of their names;
--lanes FILE, else $HUMEMOPS_WORKER_CONFIG, else ~/.config/humemops/worker.toml, else the old ~/.config/controlplane/worker.toml; re-read when the file changes) and, for every benchmark-class process
outside the timed cores whose Cpus_allowed_list lies inside one such lane, records the attribution: `other_bench_sibling_cores` (their CPU, in cores; STILL part of `other_bench_cores`, so an older
scorer reads the sample exactly as before), `other_bench_sibling_lanes` ({lane: cores}) and `other_bench_sibling_roots` (["compare2:uv(1689531)=1.31", ...]). tools/ab.py counts only
other_bench_cores - other_bench_sibling_cores toward OTHER-BENCH. The three fields are written (zero when no such load) whenever the lane table was read, and left out when it was not: a sample without
them means "unknown", and is judged strictly as before. A process that is not pinned inside a lane (an agent, a build, the solo lane, the desktop) is never a sibling.
Read-only: it never changes anything on the machine.
"""

import glob
import json
import os
import sys
import time

GROUPS = {"P0-3": range(0, 4), "E4-7": range(4, 8), "E8-11": range(8, 12), "LP12-15": range(12, 16)}
# The comparator engines' own server processes count as benchmark work too (2026-10-19: the Milvus Compose A/B lost every
# pair because milvus, etcd and minio were counted as foreign CPU on the cores the arm ran on).
# 2026-10-24: and the ArcadeDB native-image server (comm `arcadedb`, the image's /home/arcadedb/bin/arcadedb): the server-jvm-native A/B lost
# every native main round (21 of 21) because the server's own CPU on the timed cores 6,7 counted as foreign in group E4-7; java (arm A) was bench.
COMPARATOR_SERVERS = {
    "arcadedb",
    "milvus",
    "etcd",
    "minio",
    "qdrant",
    "mongod",
    "postgres",
    "memgraph",
    "arangod",
    "surreal",
    "redis-server",
    "falkordb",
    "influxd",
    "duckdb",
    "elasticsearch",
}
BENCH = {
    "java",
    "python",
    "python3",
    "pytest",
    "docker",
    "dockerd",
    "containerd",
    "containerd-shim",
    "containerd-shim-runc-v2",
    "runc",
    "mvn",
    "javac",
    "uv",
    "ninja",
    "cc1plus",
    "gcc",
    "g++",
    "ld",
    "make",
    "cmake",
    "taskset",
    "nice",
    # our own session tooling (Claude Code, the upstream watcher's gh, git, ssh to mini) is not the user's interference
    "claude",
    "node",
    "gh",
    "git",
    "ssh",
    "scp",
    "bash",
    "zsh",
    "sh",
    "sleep",
    "jq",
    "awk",
    "grep",
    "sed",
}
# Apps that can hold a camera; only their fds are scanned (scanning every process's fds every 5 s cost 1.6 cores)
CAMERA_APPS = (
    "chrome",
    "chromium",
    "firefox",
    "zoom",
    "slack",
    "teams",
    "obs",
    "discord",
    "signal",
    "webex",
    "skype",
    "meet",
)
HZ = os.sysconf("SC_CLK_TCK")


def procs():
    out = {}
    for d in glob.glob("/proc/[0-9]*"):
        try:
            with open(d + "/stat") as f:
                s = f.read()
            comm = s[s.index("(") + 1 : s.rindex(")")]
            rest = s[s.rindex(")") + 2 :].split()
            utime, stime, cpu = int(rest[11]), int(rest[12]), int(rest[36])
            out[int(d[6:])] = (comm, utime + stime, cpu, int(rest[1]), int(rest[6]))
        except Exception:
            pass
    return out


WORK = {
    "java",
    "python",
    "python3",
    "pytest",
    "docker",
    "containerd-shim",
    "containerd-shim-runc-v2",
    "runc",
    "mvn",
    "mvnd",
    "javac",
    "uv",
    "ninja",
    "cc1plus",
    "gcc",
    "g++",
    "ld",
    "make",
    "cmake",
    "native-image",
    "cargo",
    "rustc",
}  # not node/claude/bash (session tooling), not dockerd/containerd (daemons)


def is_work(comm):
    c = comm.split("/")[0]
    return c in WORK or c in COMPARATOR_SERVERS or c.startswith("java") or c.startswith("python")


def is_bench(comm):
    c = comm.split("/")[0]
    return (
        c in BENCH
        or c in COMPARATOR_SERVERS
        or c.startswith("java")
        or c.startswith("python")
        or c.startswith("kworker")
        or c.startswith("ksoftirq")
    )


def capture_open(cur):
    # microphone: a capture substream that ALSA reports RUNNING (cheap: a few small files)
    for st in glob.glob("/proc/asound/card*/pcm*c/sub*/status"):
        try:
            if "RUNNING" in open(st).read():
                return True
        except Exception:
            pass
    # camera: a /dev/video* held open by one of the camera-capable apps (only their fds are scanned)
    vids = set(glob.glob("/dev/video*"))
    if not vids:
        return False
    for pid, (comm, *_r) in cur.items():
        if not comm.lower().startswith(CAMERA_APPS):
            continue
        for fd in glob.glob(f"/proc/{pid}/fd/*"):
            try:
                if os.readlink(fd) in vids:
                    return True
            except Exception:
                pass
    return False


def pkg_temp():
    for z in glob.glob("/sys/class/thermal/thermal_zone*"):
        try:
            if open(z + "/type").read().strip() == "x86_pkg_temp":
                return int(open(z + "/temp").read()) // 1000
        except Exception:
            pass
    return None


def throttle_total():
    t = 0
    for f in glob.glob("/sys/devices/system/cpu/cpu*/thermal_throttle/core_throttle_count"):
        try:
            t += int(open(f).read())
        except Exception:
            pass
    return t


SHARED_ROOTS = {"systemd", "init", "tmux: server", "tmux", "screen", "sshd", "login"}
PF_KTHREAD = 0x200000


def parse_cpus(txt):
    out = set()
    for part in txt.replace(" ", "").split(","):
        if not part:
            continue
        lo, _, hi = part.partition("-")
        out.update(range(int(lo), int(hi or lo) + 1))
    return out


def allowed_cpus(pid):
    """Cpus_allowed_list of one process as a set (None when it cannot be read: it exited)."""
    try:
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                if line.startswith("Cpus_allowed_list:"):
                    return parse_cpus(line.split(":", 1)[1].strip())
    except Exception:
        pass
    return None


def timed_trees(cur, prev, dt, timed, busy=0.05, allowed=allowed_cpus, root_pids=None):
    """(n, roots): the distinct busy process trees pinned inside `timed`; roots are "comm(pid)" strings, sorted. `allowed(pid)` is injectable for tests."""
    cache = {}

    def pinned(pid):  # one status read per process and sample, only for busy candidates and their ancestors
        if pid not in cache:
            a = allowed(pid)
            cache[pid] = a is not None and bool(a) and a <= timed
        return cache[pid]

    roots = set()
    for pid, rec in cur.items():
        if pid not in prev or pid <= 2:
            continue
        comm, ticks, _cpu, ppid, flags = rec
        if flags & PF_KTHREAD or (ticks - prev[pid][1]) / HZ / dt <= busy or not pinned(pid):
            continue
        top, anc = pid, ppid  # climb to the topmost pinned ancestor; the next one up is the root
        while anc in cur and anc > 1 and pinned(anc):
            top, anc = anc, cur[anc][3]
        root = anc if anc in cur and anc > 1 else top
        if cur[root][0] in SHARED_ROOTS:
            root = top
        roots.add(f"{cur[root][0]}({root})")
        if root_pids is not None:
            root_pids.add(root)
    return len(roots), sorted(roots)


def sibling_lanes_of(path):
    """{lane name: set of cpus} of the accepted sibling compare lanes in the host profile at `path` (worker.toml); {} when the profile accepts fewer than 2 compare lanes, has none, or cannot be read
    (the sampler then writes no sibling fields and the scorers stay strict)."""
    try:
        import tomllib

        with open(path, "rb") as f:
            data = tomllib.load(f)
        lanes = data.get("lanes") or {}
        n = lanes.get("accepted_compare_lanes")
        if not isinstance(n, int) or isinstance(n, bool) or n < 2:
            return {}
        out = {}
        for name in sorted(k for k, v in lanes.items() if isinstance(v, dict) and v.get("class") == "compare"):
            cpus = parse_cpus(str(lanes[name].get("cpus", "")))
            if cpus:
                out[name] = cpus
        return dict(list(out.items())[:n])
    except Exception:
        return {}


def lanes_profile_path(explicit=None):
    """The host profile the sampler reads: --lanes, else $HUMEMOPS_WORKER_CONFIG, else ~/.config/humemops/worker.toml, else the old ~/.config/controlplane/worker.toml (the Worker's own order)."""
    if explicit or os.environ.get("HUMEMOPS_WORKER_CONFIG"):
        return os.path.expanduser(explicit or os.environ["HUMEMOPS_WORKER_CONFIG"])
    for p in ("~/.config/humemops/worker.toml", "~/.config/controlplane/worker.toml"):
        if os.path.exists(os.path.expanduser(p)):
            return os.path.expanduser(p)
    return os.path.expanduser("~/.config/humemops/worker.toml")


def other_bench(cur, prev, dt, timed, root_pids, busy=0.05, top=4, siblings=None, allowed=allowed_cpus, sib_out=None):
    """(cores, ["comm(pid)=cores", ...]): CPU of benchmark-class processes outside `timed` that are not inside a timed tree (descendants of root_pids).
    With `siblings` ({lane: cpus}) and a dict `sib_out`, the part of that CPU used by processes pinned inside a sibling lane is added to sib_out[(lane, top_pid)] (it stays in the returned total)."""
    per = {}
    for pid, rec in cur.items():
        if pid not in prev or pid <= 2:
            continue
        comm, ticks, cpu, ppid, flags = rec
        used = (ticks - prev[pid][1]) / HZ / dt
        if flags & PF_KTHREAD or used <= busy or cpu in timed or not is_work(comm):
            continue
        top_pid, anc, in_tree = pid, ppid, pid in root_pids
        while not in_tree and anc in cur and anc > 1:
            if anc in root_pids:
                in_tree = True
                break
            if not is_work(cur[anc][0]):
                break
            top_pid, anc = anc, cur[anc][3]
        if in_tree:
            continue
        per[top_pid] = per.get(top_pid, 0.0) + used
        if siblings and sib_out is not None:
            a = allowed(pid)
            lane = next((name for name, cpus in siblings.items() if a and a <= cpus), None)
            if lane:
                sib_out[(lane, top_pid)] = sib_out.get((lane, top_pid), 0.0) + used
    heavy = sorted(per.items(), key=lambda kv: -kv[1])
    return round(sum(per.values()), 2), [f"{cur[p][0]}({p})={v:.2f}" for p, v in heavy[:top]]


def main():
    a = sys.argv[1:]
    out = a[a.index("--out") + 1] if "--out" in a else os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
    every = float(a[a.index("--every") + 1]) if "--every" in a else 5.0
    timed = parse_cpus(a[a.index("--timed") + 1] if "--timed" in a else os.environ.get("LAPTOP_TIMED_CPUS", "6,7"))
    busy = float(a[a.index("--busy") + 1]) if "--busy" in a else 0.05
    lanes_path = lanes_profile_path(a[a.index("--lanes") + 1] if "--lanes" in a else None)
    lanes_mtime, siblings = None, {}
    prev, prev_t, prev_thr = procs(), time.time(), throttle_total()
    prev_sleep = time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()
    while True:
        time.sleep(every)
        cur, now, thr = procs(), time.time(), throttle_total()
        dt = now - prev_t
        foreign = {g: 0.0 for g in GROUPS}
        total = {g: 0.0 for g in GROUPS}
        for pid, (comm, ticks, cpu, _pp, _fl) in cur.items():
            if pid not in prev:
                continue
            used = (ticks - prev[pid][1]) / HZ / dt
            if used <= 0:
                continue
            for g, cores in GROUPS.items():
                if cpu in cores:
                    total[g] += used
                    if not is_bench(comm):
                        foreign[g] += used
        cam = capture_open(cur)
        throttle = thr - prev_thr
        # CLOCK_BOOTTIME counts suspended time and CLOCK_MONOTONIC does not: a jump is a suspend (lid closed on battery, idle)
        sleep_now = time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()
        slept = round(sleep_now - prev_sleep, 1)
        prev_sleep = sleep_now
        noisy = cam or slept > 1.0 or any(v > 0.5 for v in foreign.values())
        try:
            mt = os.stat(lanes_path).st_mtime if os.path.exists(lanes_path) else None
        except OSError:
            mt = None
        if mt != lanes_mtime:  # the lane table of the host profile, re-read when the file changes
            lanes_mtime, siblings = mt, (sibling_lanes_of(lanes_path) if mt is not None else {})
        sib = {}
        try:
            rp = set()
            n_trees, roots = timed_trees(cur, prev, dt, timed, busy, root_pids=rp)
            ob, ob_roots = other_bench(cur, prev, dt, timed, rp, busy, siblings=siblings, sib_out=sib)
        except Exception:  # never let the new checks stop the sampler: the fields are then absent (unknown)
            n_trees, roots, ob, ob_roots = None, None, None, None
        rec = {
            "ts": round(now, 1),
            "foreign": {g: round(v, 2) for g, v in foreign.items()},
            "total": {g: round(v, 2) for g, v in total.items()},
            "camera": cam,
            "pkg_c": pkg_temp(),
            "throttle": throttle,
            "slept_s": slept,
            "noisy": noisy,
        }
        if n_trees is not None:
            rec["timed_trees"], rec["timed_roots"] = n_trees, roots
            rec["other_bench_cores"], rec["other_bench_roots"] = ob, ob_roots
            if siblings:  # the attribution (humem-ops#767); absent when the lane table was not read
                rec["other_bench_sibling_cores"] = round(sum(sib.values()), 2)
                rec["other_bench_sibling_lanes"] = {
                    lane: round(sum(v for (ln, _p), v in sib.items() if ln == lane), 2)
                    for lane in sorted({ln for ln, _p in sib})
                }
                rec["other_bench_sibling_roots"] = [
                    f"{lane}:{cur[p][0]}({p})={v:.2f}"
                    for (lane, p), v in sorted(sib.items(), key=lambda kv: -kv[1])[:4]
                ]
        with open(out, "a") as f:
            f.write(json.dumps(rec) + "\n")
        prev, prev_t, prev_thr = cur, now, thr


if __name__ == "__main__":
    main()
