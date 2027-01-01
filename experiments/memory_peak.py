"""One way to measure the memory peak of a cell run, shared by the vector lane driver and the table_driver of the other six lanes (humemai/mmdbbench#378).

A run's peak is the `memory.peak` of the cgroup scope the queue put it in (the client process, its children and every thread: a client's maxrss misses
children and threads) plus, for a served engine, the peak of the engine's own Docker container, because the user scope does not contain dockerd's
containers. The queue needs 1.2 times this figure in the timed pass; a cell with no figure keeps the lane cap."""

from contextlib import contextmanager
import json
import os
import resource
import subprocess
import tempfile
import threading
import time

from hostjob import JOB_LABEL, memory_flags  # the label of a host job's containers (humem-ops#971)

CGROUP_ROOT = "/sys/fs/cgroup"
DOCKER_SCOPE_DIRS = (
    "system.slice/docker-{cid}.scope",
    "docker/{cid}",
)  # Docker with the systemd driver, then with the cgroupfs driver (cgroup v2)
MIB = 1048576.0


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def _mib(text):
    try:
        return int(text.strip()) / MIB if text else None
    except ValueError:
        return None


def _cgroup_of(pid, proc_root):
    """The cgroup (v2) path of process `pid`, or None."""
    for ln in (_read(f"{proc_root}/{pid}/cgroup") or "").splitlines():
        if ln.startswith("0::"):
            return ln[3:]
    return None


def _cgroup_dir(pid, proc_root, cgroup_root):
    """The directory of the cgroup that process `pid` has for itself, or None. A child that is still in the cgroup of the process that reads it has none yet:
    `systemd-run` moves it about 20 ms after its start, and until then the figure would be the driver's own peak (#858)."""
    cg = _cgroup_of(pid, proc_root)
    return None if cg is None or cg == _cgroup_of("self", proc_root) else cgroup_root + cg


def cgroup_peak_mib(pid, proc_root="/proc", cgroup_root=CGROUP_ROOT):
    """Peak memory in MiB of the cgroup (scope) that process `pid` is in, from `memory.peak`; None when it cannot be read (no cgroup v2, no scope)."""
    d = _cgroup_dir(pid, proc_root, cgroup_root)
    return _mib(_read(d + "/memory.peak")) if d else None


def own_cpu_max(proc_root="/proc", cgroup_root=CGROUP_ROOT):
    """The calling process's cgroup v2 CPU quota and period, in microseconds."""
    cg = _cgroup_of("self", proc_root)
    text = _read(f"{cgroup_root}{cg}/cpu.max") if cg else None
    return text.strip() if text else None


def own_peak_mib(proc_root="/proc", cgroup_root=CGROUP_ROOT):
    """`memory.peak` in MiB of the cgroup this process is in; None when it cannot be read. For a process that was started in a scope of its own."""
    cg = _cgroup_of("self", proc_root)
    return _mib(_read(f"{cgroup_root}{cg}/memory.peak")) if cg else None


def own_scope_use(proc_root="/proc", cgroup_root=CGROUP_ROOT):
    """CPU seconds and MiB read and written by every process of the cgroup this one is in, since the cgroup was made. For a test whose database is a child of
    the driver (#1112), this is what the driver's own `getrusage` misses. {} when it cannot be read."""
    cg = _cgroup_of("self", proc_root)
    if not cg:
        return {}
    out = {}
    for ln in (_read(f"{cgroup_root}{cg}/cpu.stat") or "").splitlines():
        if ln.startswith("usage_usec"):
            out["scope_cpu_s"] = int(ln.split()[1]) / 1e6
    io = _read(f"{cgroup_root}{cg}/io.stat")
    if io is not None:
        pairs = [kv.partition("=") for ln in io.splitlines() for kv in ln.split()[1:]]
        out["scope_io_read_mib"] = sum(int(v) for k, _, v in pairs if k == "rbytes") / MIB
        out["scope_io_write_mib"] = sum(int(v) for k, _, v in pairs if k == "wbytes") / MIB
    return out


SPLIT_KEYS = ("anon", "file", "shmem")


def _split(text):
    """{anon, file, shmem} in MiB from the text of a `memory.stat`; {} when it has none. `memory.peak` counts the file cache, which the kernel gives back when a
    process needs the memory; `anon` (heaps, buffers) it cannot. `shmem` (the shared buffers of PostgreSQL) is also counted in `file`."""
    kv = (ln.split() for ln in (text or "").splitlines())
    return {p[0]: int(p[1]) / MIB for p in kv if len(p) == 2 and p[0] in SPLIT_KEYS}


def cgroup_split_mib(pid, proc_root="/proc", cgroup_root=CGROUP_ROOT):
    """What the memory of the cgroup of process `pid` is now (`_split`); {} when it cannot be read."""
    d = _cgroup_dir(pid, proc_root, cgroup_root)
    return _split(_read(d + "/memory.stat")) if d else {}


def container_split_mib(cid, cgroup_root=CGROUP_ROOT):
    """What the memory of a Docker container is now, by its full id (`_split`); {} when it cannot be read."""
    for d in DOCKER_SCOPE_DIRS:
        v = _split(_read(f"{cgroup_root}/{d.format(cid=cid)}/memory.stat"))
        if v:
            return v
    return {}


def split_fields(prefix, split):
    """The row fields of a split: `<prefix>_anon_mib`, `<prefix>_file_mib` and `<prefix>_shmem_mib`, those that were read."""
    return {f"{prefix}_{k}_mib": round(split[k], 1) for k in SPLIT_KEYS if k in split}


def container_peak_mib(cid, cgroup_root=CGROUP_ROOT):
    """Peak memory in MiB of a Docker container by its full id, from the `memory.peak` of its own cgroup; None when it cannot be read."""
    for d in DOCKER_SCOPE_DIRS:
        v = _mib(_read(f"{cgroup_root}/{d.format(cid=cid)}/memory.peak"))
        if v is not None:
            return v
    return None


def cgroup_swap_max(directory):
    """`memory.swap.max` of a cgroup directory in bytes (0: no swap), -1 for no limit (`max`); None when it cannot be read."""
    v = (_read(f"{directory}/memory.swap.max") or "").strip()
    return -1 if v == "max" else int(v) if v.isdigit() else None


def container_swap_max(cid, cgroup_root=CGROUP_ROOT):
    """`cgroup_swap_max` of a Docker container by its full id. A row carries it as `server_swap_max_bytes` (mmdbbench#794: a served engine must have no swap,
    as an embedded one has none)."""
    for d in DOCKER_SCOPE_DIRS:
        v = cgroup_swap_max(f"{cgroup_root}/{d.format(cid=cid)}")
        if v is not None:
            return v
    return None


def loosest_swap(values):
    """Of several `cgroup_swap_max` readings the one that allows the most swap (-1, no limit, above all); None when there is none."""
    values = [v for v in values if v is not None]
    return None if not values else -1 if -1 in values else max(values)


def container_peak_by_name_mib(name, run=subprocess.run, cgroup_root=CGROUP_ROOT):
    """`container_peak_mib` of a running container given by name (one `docker inspect` for its id); None when it is gone or unreadable."""
    try:
        p = run(["docker", "inspect", "-f", "{{.Id}}", name], capture_output=True, text=True)
    except OSError:
        return None
    cid = (p.stdout or "").strip()
    return None if p.returncode or not cid else container_peak_mib(cid, cgroup_root)


# A Java server whose heap ran out is not killed by the kernel: it throws this into its log, and exits by itself (`-XX:+ExitOnOutOfMemoryError`: the JVM image of
# ArcadeDB, Elasticsearch) or stays up and fails its requests (Neo4j, ArcadeDB native). For the harness both are a run out of memory (#1296).
JAVA_OOM = b"java.lang.OutOfMemoryError"
JAVA_LOGS_ENV = "JAVA_SERVER_LOG_LIST"  # the file that lists the logs of this test's child servers; a forked child or a step inherits the name
os.environ.setdefault(JAVA_LOGS_ENV, f"/tmp/java-server-logs-{os.getpid()}")  # the container's own /tmp


def watch_java_log(path):
    """Count the Java out-of-memory errors of the child server that writes its log to `path` (`oom_kill_count`)."""
    with open(os.environ[JAVA_LOGS_ENV], "a", encoding="utf-8") as f:
        f.write(path + "\n")


def note_java_oom(output):
    """The same for a Java tool that has ended (`neo4j-admin`): keep its `output` as a log when it says that the heap ran out."""
    if JAVA_OOM.decode() in output:
        handle, path = tempfile.mkstemp(prefix="java-tool-", suffix=".log")
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            f.write(output)
        watch_java_log(path)


def java_oom_count():
    """How often the logs of this test's child servers say that the Java heap ran out."""
    count = 0
    for path in set((_read(os.environ[JAVA_LOGS_ENV]) or "").splitlines()):
        try:
            with open(path, "rb") as f:
                count += sum(JAVA_OOM in line for line in f)
        except OSError:
            pass  # removed with its server's folder
    return count


def container_java_oom(name, run=None):
    """True when the log of the container `name` says that its Java heap ran out; False when it is gone or unreadable. Only the end of the log is read, within a
    limit of time: the watchdog asks this before it stops a run."""
    try:
        p = (run or subprocess.run)(
            ["docker", "logs", "--tail", "20000", name], capture_output=True, text=True, errors="replace", timeout=10
        )
    except (OSError, subprocess.SubprocessError):
        return False
    marker = JAVA_OOM.decode()
    return p.returncode == 0 and (marker in (p.stdout or "") or marker in (p.stderr or ""))


def container_oom_killed(name, run=None):
    """True when the kernel's out-of-memory killer hit the container `name` at its `--memory` limit (`State.OOMKilled`); False when it is gone or unreadable."""
    try:
        p = (run or subprocess.run)(
            ["docker", "inspect", "-f", "{{.State.OOMKilled}}", name], capture_output=True, text=True
        )
    except OSError:
        return False
    return p.returncode == 0 and (p.stdout or "").strip() == "true"


def _oom_kills(cgroup_dir):
    """The `oom_kill` count of a cgroup directory's `memory.events`; None when it cannot be read."""
    for ln in (_read(f"{cgroup_dir}/memory.events") or "").splitlines():
        key, _, value = ln.partition(" ")
        if key == "oom_kill":
            return int(value)
    return None


_CONTAINERS = {}  # container name -> (its full id, whether its kill count was ever read)


def _container_kills(name, run, cgroup_root):
    """The `oom_kill` count of the cgroup of the container `name`, or None. Docker is asked for the id once per server: after that only the file is read."""
    cid, was_read = _CONTAINERS.get(name, (None, False))
    for _ in range(2):
        if cid is None:
            try:
                p = (run or subprocess.run)(
                    ["docker", "inspect", "-f", "{{.Id}}", name], capture_output=True, text=True
                )
            except OSError:
                return None
            cid = (p.stdout or "").strip() if p.returncode == 0 else ""
            if not cid:
                return None
        for d in DOCKER_SCOPE_DIRS:
            kills = _oom_kills(f"{cgroup_root}/{d.format(cid=cid)}")
            if kills is not None:
                _CONTAINERS[name] = (cid, True)
                return kills
        _CONTAINERS[name] = (cid, False)
        if not was_read:
            return None
        cid, was_read = None, False  # it was readable and is not any more: stopped, or made again under the same name
    return None


def container_oom_state(name, run=None, cgroup_root=CGROUP_ROOT):
    """What says now whether the container `name` was killed for memory: `kills`, the count of its own cgroup (None once it stopped, or unreadable), and, only
    then, `flag`, `State.OOMKilled`, which stays true for the life of the container. `killed_since` compares two of these."""
    kills = _container_kills(name, run, cgroup_root)
    return {"kills": kills, "flag": None if kills is not None else container_oom_killed(name, run)}


def killed_since(before, now):
    """True when a container was killed for memory between the two `container_oom_state` readings (`before` None: since it started). With the count readable, the
    count decides. Without it, the flag decides, and a flag that was already up when the count could not be read either is an earlier kill."""
    before = before or {}
    if now["kills"] is not None:
        return now["kills"] > (before.get("kills") or 0)
    return bool(now["flag"]) and (not before.get("flag") or before.get("kills") is not None)


def oom_kill_count(proc_root="/proc", cgroup_root=CGROUP_ROOT):
    """How often something here ran out of memory: the processes the kernel has killed for memory in the cgroup of this process and below it (`memory.events`), plus
    the Java heap errors in the logs of the child servers (`java_oom_count`); None when the cgroup cannot be read. A rise while a child ran says a process of that
    child, or its server, ran out of memory, and was not ended by anyone else."""
    cg = _cgroup_of("self", proc_root)
    kills = _oom_kills(cgroup_root + cg) if cg else None
    return None if kills is None else kills + java_oom_count()


BREACH_FRACTION = 0.95  # a run whose peak reached this share of its memory limit hit the limit (the peak counts the file cache, so it is a bound, not a proof)
OOM_EXIT_CODES = (-9, 137)  # a child killed by SIGKILL, as the kernel's out-of-memory kill does


def ended_for_memory(returncode, peak_mib, limit_mb, flagged=False):
    """True when a run that left no row of its own ended because it ran out of memory at `limit_mb`: its child was killed by SIGKILL and its cgroup peak reached
    `BREACH_FRACTION` of the limit, or something that holds memory for it (a server container) says it was OOM-killed (`flagged`). One rule for every lane (#878)."""
    if flagged:
        return True
    return bool(
        returncode in OOM_EXIT_CODES and peak_mib is not None and limit_mb and peak_mib >= BREACH_FRACTION * limit_mb
    )


ANSWERS = ("answered", "reached", "not reached", "wrong", "cannot express")  # the outcomes of a run that got its answer
SERVER_KILLED = "server killed for memory"


def killed_without_answer(outcome, oom_killed):
    """True when a served engine's container was OOM-killed and the run gave no answer (over cap, not finished, an error, no outcome): the run ended for memory,
    whatever its row calls it. Below the cap it runs again at the cap; at the cap it is `out of memory`. One rule for every lane (#794)."""
    return bool(oom_killed) and outcome not in ANSWERS


def filled_limit(client_mib, server_mib, limit_mib, cap_mib, oom_killed=False):
    """True when a run reached its memory limit `limit_mib`: its own scope's peak, or its server container's, reached `BREACH_FRACTION` of it (a container never gets
    more than the cell's cap `cap_mib`), or that container was OOM-killed. Below the cap such a run says the limit was too small, not what the cell needs. One rule for
    every lane (#858, #878, #794)."""
    if oom_killed:
        return True
    if not limit_mib:
        return False
    if client_mib is not None and client_mib >= BREACH_FRACTION * limit_mib:
        return True
    return server_mib is not None and server_mib >= BREACH_FRACTION * min(limit_mib, cap_mib or limit_mib)


def run_peak_mib(cgroup_mib, container_mib):
    """The peak of one run: its cgroup peak plus its container's own peak. A missing reading adds nothing; with neither reading there is no figure (None)."""
    parts = [x for x in (cgroup_mib, container_mib) if x is not None]
    return sum(parts) if parts else None


class Watch:
    """The running maximum of the cgroup peak of one run, read at every `poll`. `memory.peak` only grows, so the last reading before the run ends is its
    peak (a lower bound by the last poll).

    With `split_every_s` (a calibration run, never a timed one: the kernel sums its counters on each read of `memory.stat`) it also keeps the highest anonymous
    memory, file cache and shared memory seen, each by itself, read at most once in that many seconds (`split_mib`)."""

    def __init__(
        self, pid, read=cgroup_peak_mib, split_every_s=None, read_split=cgroup_split_mib, clock=time.monotonic
    ):
        self.pid, self.read, self.peak_mib = pid, read, None
        self.split_every_s, self.read_split, self.clock = split_every_s, read_split, clock
        self.split_mib, self.split_at = {}, None

    def poll(self):
        m = self.read(self.pid)
        if m is not None:
            self.peak_mib = m if self.peak_mib is None else max(self.peak_mib, m)
        if self.split_every_s is not None:
            now = self.clock()
            if self.split_at is None or now - self.split_at >= self.split_every_s:
                self.split_at = now
                for k, v in self.read_split(self.pid).items():
                    self.split_mib[k] = max(self.split_mib.get(k, 0.0), v)
        return self.peak_mib


# ---------------------------------------------------------------------------------------------------------------------------------------------------------------
# The figures a row prints (humemai/mmdbbench#901). They mean the same for an embedded C or Rust engine, a JVM inside the Python process and a server in a container:
#   mem_owned_mib  the peak of anonymous plus shared memory (heaps, buffers, shared_buffers) of the client scope and of every container of the cell, summed at the SAME tick.
#   mem_file_mib   the peak of the file cache of the same cgroups (mapped files and read pages), by itself, never added to the first: the kernel gives it back.
#   disk_bytes     the blocks allocated on disk after a clean close (`disk_bytes`), one helper for every engine; the apparent size stays beside it where an engine had one.
#   cpu            client plus server CPU seconds over the timed window, cores used and CPU per operation.
#   cpu_nr_periods, cpu_nr_throttled, cpu_throttled_ms  what the CPU quotas did over the same window (None without a window or a readable cgroup).
#   cpu_cores_used_mean  client plus server CPU seconds over the window, divided by its wall time (`cores_used`); None without a window or a readable
#                  `cpu.stat`. Above `cell_cores` the client and the server together used more than one share. Lifecycle and ingest cells mark no window,
#                  so these four fields are None on their rows.
# The limits and the queue keep reading `memory.peak` (cache included), because that is what the kernel enforces: `cgroup_peak_mib` and `run_peak_mib` above are not these.


def disk_bytes(path, skip=(), count_root=True):
    """Bytes allocated on disk (`st_blocks` x 512) by a file or a directory tree, as `du` counts them: a sparse file and a preallocated file that was never written count what the filesystem gave
    them, not their length, and each inode counts once (a hard link adds nothing). `skip` names entries of the top folder that are left out; `count_root=False` leaves out the top folder's own
    blocks. None when the path does not exist or a part of it cannot be read. Call it after the engine closed cleanly."""
    if not path or not os.path.lexists(path):
        return None
    seen, total = set(), 0

    def add(p):
        st = os.lstat(p)
        if (st.st_dev, st.st_ino) in seen:
            return 0
        seen.add((st.st_dev, st.st_ino))
        return st.st_blocks * 512

    def fail(e):
        if not isinstance(e, FileNotFoundError):
            raise e

    try:
        if os.path.islink(path) or not os.path.isdir(path):
            return add(path)
        if count_root:
            total += add(path)
        for root, dirs, files in os.walk(path, onerror=fail):
            if root == path:
                dirs[:] = [d for d in dirs if d not in skip]
                files = [f for f in files if f not in skip]
            for n in dirs + files:
                try:
                    total += add(os.path.join(root, n))
                except FileNotFoundError:
                    pass
    except OSError:
        return None
    return total


def volume_disk_bytes(volume, image, run=subprocess.run, memory="512m", extra=()):
    """`disk_bytes` of a Docker volume: `du -sk` in a throwaway container of `image` (any image with `du`; a server image without a shell cannot be used) that mounts it read only. None when it fails.
    The volume must not be in use by a running server: call it after the container stopped."""
    try:
        p = run(
            [
                "docker",
                "run",
                *JOB_LABEL,
                "--rm",
                "--label",
                "mmdb.table_lanes=1",
                *memory_flags(memory),
                *extra,
                "--entrypoint",
                "du",
                "-v",
                f"{volume}:/v:ro",
                image,
                "-sk",
                "/v",
            ],
            capture_output=True,
            text=True,
        )
        return int(p.stdout.split()[0]) * 1024 if p.returncode == 0 and p.stdout.split() else None
    except (OSError, ValueError):
        return None


NOT_RECORDED = "not recorded"  # a disk figure that could not be measured: never 0
# what the harness itself writes into a store folder (records, volume markers, payload copies, logs); everything else there was left by the engine
HARNESS_FILES = (
    "load.json",
    "store.json",
    "volume.txt",
    "load_id",
    "vectors.json",
    "vectors.json.tmp",
    "redis_spec.json",
    "mongoimport.log",
    "records.ndjson",
    "edges.ndjson",
    "message_ids.csv",
    "csv",
    "ndjson",
)
VOLUME_KEYS = ("volume", "volumes", "state_volume")


def store_volumes(folder, record=None):
    """The Docker volumes of a built store: the ones its load record names, and the ones in the marker files a later run opens the store by (`store.json`, `volume.txt`)."""
    records, found = [record or {}], []
    if folder:
        text = _read(os.path.join(folder, "store.json"))
        if text:
            records.append(json.loads(text))
        records.append({"volume": (_read(os.path.join(folder, "volume.txt")) or "").strip()})
    for rec in records:
        for key in VOLUME_KEYS:
            v = rec.get(key)
            found += [v] if isinstance(v, str) else list(v or ())
    return list(dict.fromkeys(v for v in found if v))


def _volume_exists(volume, run):
    """`docker run -v` would create a missing volume and measure it as empty, so ask first. False without a docker program."""
    try:
        return run(["docker", "volume", "inspect", volume], capture_output=True, text=True).returncode == 0
    except OSError:
        return False


def store_disk_bytes(folder, volumes=(), images=(), run=subprocess.run):
    """The one disk figure of a built store (#901): everything the engine left in its store folder (the harness's own files apart) and in its volumes, as allocated blocks, after a clean stop
    or close. `images`: tried in turn for the `du` of a volume. NOT_RECORDED when a part cannot be measured, or nothing was left on disk."""
    total = 0
    if folder:
        total = disk_bytes(folder, skip=HARNESS_FILES, count_root=False)
        if total is None:
            return NOT_RECORDED
    for volume in volumes:
        size = None
        if _volume_exists(volume, run):
            for image in dict.fromkeys(i for i in images if i):
                size = volume_disk_bytes(volume, image, run, extra=("--user", "0", "--pull", "never"))
                if size is not None:
                    break
        if size is None:
            return NOT_RECORDED
        total += size
    return total or NOT_RECORDED


def _own_cgroup_dir(proc_root="/proc", cgroup_root=CGROUP_ROOT):
    """The cgroup directory of this process when it has a memory limit of its own (the client scope the queue made); None otherwise, so a smoke run outside a scope does not read a
    session's memory as the client's."""
    cg = _cgroup_of("self", proc_root)
    if cg is None:
        return None
    d = cgroup_root + cg
    mx = _read(d + "/memory.max")
    return d if mx and mx.strip() != "max" else None


def _proc_owned_mib(proc_root="/proc"):
    """RssAnon plus RssShmem of this process: the fallback when there is no scope (children are not in it)."""
    v = {}
    for ln in (_read(f"{proc_root}/self/status") or "").splitlines():
        k, _, rest = ln.partition(":")
        if k in ("RssAnon", "RssShmem", "RssFile"):
            v[k] = int(rest.split()[0]) / 1024.0
    return None if "RssAnon" not in v else (v["RssAnon"] + v.get("RssShmem", 0.0), v.get("RssFile", 0.0))


def _stat_owned_file(text):
    """(owned, file) in MiB from a `memory.stat`: anon + shmem, and the file cache without the shmem that the kernel also counts in `file`."""
    s = _split(text)
    if "anon" not in s:
        return None
    sh = s.get("shmem", 0.0)
    return s["anon"] + sh, max(s.get("file", 0.0) - sh, 0.0)


def _cpu_usec(text):
    for ln in (text or "").splitlines():
        if ln.startswith("usage_usec"):
            return int(ln.split()[1])
    return None


QUOTA_STATS = (
    "nr_periods",
    "nr_throttled",
    "throttled_usec",
)  # the lines of `cpu.stat` that say what the CPU quota did
QUOTA_KEYS = ("cpu_nr_periods", "cpu_nr_throttled", "cpu_throttled_ms")  # the same, as row fields


def _quota_stat(text):
    """(nr_periods, nr_throttled, throttled_usec) of a `cpu.stat`, or None when a line is missing (no CPU controller on the cgroup, or unreadable)."""
    v = dict(ln.split(None, 1) for ln in (text or "").splitlines() if " " in ln)
    try:
        return tuple(int(v[k]) for k in QUOTA_STATS)
    except (KeyError, ValueError):
        return None


def _shared_snapshot(proc_root, cgroup_root):
    directory = _own_cgroup_dir(proc_root, cgroup_root)
    if not directory:
        raise ValueError("shared CPU accounting requires a limited cgroup")
    with open(directory + "/cpu.stat", encoding="utf-8") as stream:
        stat = os.fstat(stream.fileno())
        text = stream.read()
    counters = {}
    for line in text.splitlines():
        fields = line.split()
        if not fields or fields[0] not in ("usage_usec", *QUOTA_STATS):
            continue
        if len(fields) != 2 or not fields[1].isdecimal() or fields[0] in counters:
            raise ValueError(f"invalid shared CPU counter: {line}")
        counters[fields[0]] = int(fields[1])
    if len(counters) != 1 + len(QUOTA_STATS):
        raise ValueError("incomplete shared CPU counters")
    return (directory, stat.st_dev, stat.st_ino), counters


def _shared_delta(start, end):
    group, before = start
    current, after = end
    if current != group or any(after[key] < value for key, value in before.items()):
        raise ValueError("shared CPU group changed or counters decreased")
    return {key: after[key] - value for key, value in before.items()}


@contextmanager
def shared_cpu_window(proc_root="/proc", cgroup_root=CGROUP_ROOT):
    """Report one group delta after the host verifies a shared cell. Never add child or process CPU."""
    start = _shared_snapshot(proc_root, cgroup_root)
    delta = {}
    yield delta
    delta.update(_shared_delta(start, _shared_snapshot(proc_root, cgroup_root)))


def cpu_self_s():
    """CPU seconds of this process, its threads and the children it has waited for (a JVM inside it is its threads)."""
    a, b = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime + a.ru_stime + b.ru_utime + b.ru_stime


class Meter:
    """The memory and CPU figures of one cell run, read inside the cell process (humemai/mmdbbench#901).

    Set shared_group to the verified parent path in the driver namespace, with the driver directly in that group. In that mode every mark uses the group
    counters. For a database inside the driver, embedded also keeps the process clock for short calls without client processes.
    A failed group reading invalidates the whole CPU window, and the caller must reject any row with cpu_meter_error.

    A thread reads `memory.stat` of the client scope and of every container added with `add_container`, once per `period_s`, and keeps the highest of owned and of file cache, each
    summed over the cgroups at one tick. `reset()` starts the peaks again from now: the harness's own work (copy, hash) is done before it. `stop()` takes the last sample and returns
    the row fields; call it before the engine closes. The cost of the thread is counted (`mem_sampler_cost_s`) and is on the row."""

    def __init__(self, period_s=1.0, proc_root="/proc", cgroup_root=CGROUP_ROOT, *, shared_group=None):
        self.period_s, self.proc_root, self.cgroup_root = period_s, proc_root, cgroup_root
        self.client_dir = _own_cgroup_dir(proc_root, cgroup_root)
        self.cids, self.names, self.lock = [], {}, threading.Lock()
        self.owned = self.file = None
        self.swap_max = set()  # every `memory.swap.max` read of a server container
        self.samples, self.cost_s = 0, 0.0
        self._window = 0  # a reading belongs to the window in which it started
        self._open, self.acc, self._stop, self._t = None, [0.0, 0.0, 0.0, 0.0, 0, 0], threading.Event(), None
        self.quota, self.quota_parts, self.quota_lost, self._quota_open = [0, 0, 0], 0, False, None
        self.cpu_lost = False  # a server's `cpu.stat` could not be read at a mark: the CPU sum lacks it
        self.live_children = False  # client processes run during the timed part: only the scope's counter sees them
        self.shared = shared_group is not None
        self.embedded = False
        self.external_server = False
        self._shared_last = self._shared_error = None
        if self.shared and self.client_dir and self.client_dir != cgroup_root + shared_group:
            raise ValueError("driver must run directly in the verified shared group")
        if self.shared and not self.client_dir:
            raise ValueError("shared CPU accounting requires a limited cgroup")

    def add_container(self, cid):
        if self.shared:
            self.external_server = True
            self._shared_error = "shared meter cannot register a separate container"
            raise ValueError(self._shared_error)
        with self.lock:
            if cid and cid not in self.cids:
                self.cids.append(cid)

    def _inspect(self, name):
        try:
            return subprocess.run(
                ["docker", "inspect", "-f", "{{.Id}}", name], capture_output=True, text=True
            ).stdout.strip()
        except OSError:
            return ""

    def add_container_name(self, name):
        """Add a container by name. Its id is looked up now, and again when its cgroup is gone (a restart under the same name makes a new container); outside any timed span."""
        if self.shared:
            self.external_server = True
            self._shared_error = "shared meter cannot register a separate container"
            raise ValueError(self._shared_error)
        with self.lock:
            self.names[name] = self._inspect(name)
        return self.names[name] or None

    def _container_dir(self, cid):
        for d in DOCKER_SCOPE_DIRS:
            p = f"{self.cgroup_root}/{d.format(cid=cid)}"
            if os.path.isdir(p):
                return p
        return None

    def _dirs(self):
        """The cgroup directories of every container now (ids given, and names, looked up again when the id has no cgroup)."""
        with self.lock:
            cids, names = list(self.cids), dict(self.names)
        out = [d for d in (self._container_dir(c) for c in cids) if d]
        for name, cid in names.items():
            d = self._container_dir(cid) if cid else None
            if d is None:
                cid = self._inspect(name)
                with self.lock:
                    self.names[name] = cid
                d = self._container_dir(cid) if cid else None
            if d:
                out.append(d)
        return out

    def read_now(self):
        """(owned MiB, file MiB) of everything now, or None. None too when one part, the client or a server container, cannot be read: a part is not the memory of the engine."""
        parts = []
        if self.client_dir:
            parts.append(_stat_owned_file(_read(self.client_dir + "/memory.stat")))
        else:
            parts.append(_proc_owned_mib(self.proc_root))
        dirs = self._dirs()
        with self.lock:
            expected = len(self.cids) + len(self.names)
        servers = [_stat_owned_file(_read(d + "/memory.stat")) for d in dirs]
        if len(dirs) != expected or None in servers or None in parts:
            return None
        for d in dirs:
            self.swap_max.add(cgroup_swap_max(d))
        parts += servers
        return sum(p[0] for p in parts), sum(p[1] for p in parts)

    def sample(self):
        t0 = time.perf_counter()
        with self.lock:
            window = self._window
        # Container lookup can block. Let reset start a new window while this read finishes.
        v = self.read_now()
        with self.lock:
            self.cost_s += time.perf_counter() - t0
            if v and window == self._window:
                self.owned = v[0] if self.owned is None else max(self.owned, v[0])
                self.file = v[1] if self.file is None else max(self.file, v[1])
                self.samples += 1

    def reset(self):
        """Start the peaks and sample count again. Keep the sampler's total cost, including work done during setup."""
        with self.lock:
            self._window += 1
            self.owned = self.file = None
            self.samples = 0
        self.sample()

    def _loop(self):
        while not self._stop.wait(self.period_s):
            self.sample()

    def start(self):
        self.sample()
        self._t = threading.Thread(target=self._loop, daemon=True)
        self._t.start()
        return self

    def _cpu_snapshot(self):
        """Read each server once. A replacement can reuse a scope path but has a new counter file."""
        with self.lock:
            expected = len(self.cids) + len(self.names)
        usage, quota = {}, {}
        for d in self._dirs():
            try:
                with open(d + "/cpu.stat", encoding="utf-8") as f:
                    key = (d, os.fstat(f.fileno()).st_ino)
                    text = f.read()
                value = _cpu_usec(text)
            except (OSError, ValueError, IndexError):
                return None, None
            if value is None or value < 0:
                return None, None
            usage[key] = value
            quota[key] = _quota_stat(text)
        if len(usage) != expected:
            return None, None
        if not self.client_dir:
            return usage, None
        quota[self.client_dir] = _quota_stat(_read(self.client_dir + "/cpu.stat"))
        return usage, None if None in quota.values() else quota

    def _quota_add(self, before, after):
        """Add one timed part. A part with an end that could not be read, or with other cgroups at its end (a restarted container counts from zero), loses
        the figure of the whole run: a sum over some parts or some cgroups is not the figure."""
        if before is None or after is None or before.keys() != after.keys():
            self.quota_lost = True
            return
        for d in before:
            for i in range(3):
                delta = after[d][i] - before[d][i]
                if delta < 0:
                    self.quota_lost = True
                    return
                self.quota[i] += delta
        self.quota_parts += 1

    def quota_fields(self):
        """What the CPU quotas did during the timed parts, summed over the client scope and the server containers (2026-12-24): periods with a runnable
        task, periods in which a cgroup was held back, and the time it was held back. None when the run marked no timed part or a cgroup was unreadable."""
        if self.quota_lost or not self.quota_parts:
            return dict.fromkeys(QUOTA_KEYS)
        periods, throttled, usec = self.quota
        return dict(zip(QUOTA_KEYS, (periods, throttled, round(usec / 1000, 3))))

    def _client_clocks(self, end):
        """(scope `cpu.stat` seconds or None, `getrusage` seconds). The scope counts every thread and every child process as it runs, but the kernel brings a RUNNING task up to date only at a
        scheduler tick or a switch (1 to 4 ms); `getrusage` brings the caller up to date, but sees a child only once it was waited for. The order keeps our own file read out of the
        `getrusage` figure: the file first at a start mark, `getrusage` last; at an end mark `getrusage` first, the file last."""
        if end:
            ru = cpu_self_s()
        u = _cpu_usec(_read(self.client_dir + "/cpu.stat")) if self.client_dir else None
        if not end:
            ru = cpu_self_s()
        return (None if u is None else u / 1e6), ru

    def mark(self, name, ops=0):
        """Mark the start or the end of one timed part (a few file reads, called outside the clock). Pairs accumulate: a lane with several timed parts marks each, and the figures are the sums.
        `ops` on an end mark is the number of operations the part timed. The client clocks are read last in a start mark and first in an end mark, so that our own reads of the server are not
        in the client's CPU."""
        if self.shared:
            return self._shared_mark(name, ops)
        if name == "start":
            srv, self._quota_open = self._cpu_snapshot()
            self._open = (srv,) + self._client_clocks(False) + (time.perf_counter(),)
        elif self._open:
            t1 = time.perf_counter()
            cg1, ru1 = self._client_clocks(True)
            srv1, quota = self._cpu_snapshot()
            self._quota_add(self._quota_open, quota)
            srv0, cg0, ru0, t0 = self._open
            self._open = None
            self.acc[0] += t1 - t0
            if srv0 is None or srv1 is None or srv0.keys() != srv1.keys() or any(srv1[k] < srv0[k] for k in srv0):
                self.cpu_lost = self.quota_lost = True
            else:
                self.acc[1] += sum(srv1[k] - srv0[k] for k in srv0) / 1e6
            self.acc[2] += ru1 - ru0
            if self.acc[3] is not None and cg0 is not None and cg1 is not None:
                self.acc[3] += cg1 - cg0
            else:
                self.acc[3] = None
            self.acc[4] += ops
            self.acc[5] += 1

    def _shared_mark(self, name, ops):
        # Keep the error sticky without interrupting the release of clients waiting at a barrier.
        if self._shared_error:
            return
        try:
            if name not in ("start", "end") or (name == "start") == (self._open is not None):
                raise ValueError("unpaired shared CPU mark")
            if name == "end":
                t1 = time.perf_counter()
                if self.embedded:
                    self.acc[2] += cpu_self_s() - self._ru_start
            current = _shared_snapshot(self.proc_root, self.cgroup_root)
            if current[0][0] != self.client_dir:
                raise ValueError("shared CPU group changed")
            if self._shared_last is not None:
                delta = _shared_delta(self._shared_last, current)
            self._shared_last = current
            if name == "start":
                if self.embedded:
                    self._ru_start = cpu_self_s()
                self._open = time.perf_counter()
                return
            self.acc[0] += t1 - self._open
            self._open = None
            self.acc[3] += delta["usage_usec"] / 1e6
            self.acc[4] += ops
            self.acc[5] += 1
            for i, key in enumerate(QUOTA_STATS):
                self.quota[i] += delta[key]
            self.quota_parts += 1
        except (OSError, ValueError) as error:
            self._shared_error = str(error) or type(error).__name__
            self.cpu_lost = self.quota_lost = True

    SCOPE_MIN_PART_S = 0.1  # parts at least this long on average take the client's CPU from its scope (where client processes run, in one long part); shorter ones from getrusage

    def cpu_fields(self):
        wall, sv, ru, cg, ops, parts = self.acc
        if self.shared:
            error = self._shared_error
            if not error and self._open is not None:
                error = "unfinished shared CPU window"
            if not error and parts and wall <= 0:
                error = "non-positive shared CPU window"
            if error:
                return {"cpu_source": "shared_cgroup", "cpu_meter_error": error}
            if not parts:
                return {}
            # A scheduler tick can exceed a whole short query. Keep the higher
            # resolution clock only when it covers the entire database and client.
            process = self.embedded and not self.live_children and wall / parts < self.SCOPE_MIN_PART_S
            used = ru if process else cg
            out = {
                "cpu_source": "rusage" if process else "shared_cgroup",
                "cpu_window_s": used,
                "cpu_window_wall_s": wall,
                "cores_used": used / wall,
            }
            if ops:
                out["cpu_ms_per_op"] = 1000 * used / ops
            return out
        if wall <= 0:
            return {}
        use_scope = cg is not None and self.client_dir and (self.live_children or wall / parts >= self.SCOPE_MIN_PART_S)
        cl = cg if use_scope else ru
        out = {
            "cpu_window_client_s": cl,
            "cpu_window_server_s": sv,
            "cpu_window_s": cl + sv,
            "cpu_window_wall_s": wall,
            "cores_used": (cl + sv) / wall,
            "cpu_source": "cgroup" if use_scope else "rusage",
        }
        if self.cpu_lost:  # a server's share is missing: only what the client used is known
            return {k: out[k] for k in ("cpu_window_client_s", "cpu_window_wall_s", "cpu_source")}
        if ops:
            out["cpu_ms_per_op"] = 1000 * (cl + sv) / ops
        return out

    def stop(self):
        self._stop.set()
        if self._t:
            self._t.join(timeout=5)
        self.sample()  # the last sample, before the engine closes
        swap = loosest_swap(self.swap_max)
        cpu = self.cpu_fields()
        return {
            **({} if swap is None else {"server_swap_max_bytes": swap}),  # the swap a server container could use
            "mem_owned_mib": None if self.owned is None else round(self.owned, 1),
            "mem_file_mib": None if self.file is None else round(self.file, 1),
            "mem_source": "cgroup" if self.client_dir else "proc",
            "mem_sampler_period_s": self.period_s,
            "mem_sampler_samples": self.samples,
            "mem_sampler_cost_s": round(self.cost_s, 4),
            **(dict.fromkeys(QUOTA_KEYS) if "cpu_meter_error" in cpu else self.quota_fields()),
            "cpu_cores_used_mean": None if self.cpu_lost else cpu.get("cores_used"),
        }


METER = None  # the Meter of this cell process, set by the lane that runs the cell; None outside a cell


def start_meter(**kw):
    global METER
    METER = Meter(**kw).start()
    return METER


def window_mark(name, ops=0):
    """Mark the start or the end of a timed part on the cell's meter, right outside the loop whose wall time is the reported metric; nothing when there is no meter. `ops`: on an end
    mark, the operations the part timed."""
    if METER is not None:
        METER.mark(name, ops)


_COUNTING = False


def count_calls():
    """From now on `call_mark` marks: a lane calls this after its cold pass, so that only the timed executions are in the CPU figure."""
    global _COUNTING
    _COUNTING = True


def call_mark(name):
    """`window_mark` for one timed call of a lane's `one()` helper, placed inside its watchdog and outside its clock; one operation per end mark. Nothing before `count_calls()`."""
    if _COUNTING:
        window_mark(name, 1 if name == "end" else 0)


# ---------------------------------------------------------------- the stages of a load (humemai/mmdbbench#794)


class StageMeter(Meter):
    """The memory of a load, stage by stage: the peak of a load says nothing about when it came, and the index build often needs more than the data did.

    The stages of the database's own work are `data`, `index`, and `finish`. `prepare` (from the start to the load's first mark) and `check` are the harness's work around it: reading and
    writing input files, counting and reading back what was stored, stopping a server. They are recorded and are no part of `load_mem_owned_mib`. `stage(name)` ends one stage and starts the next. Every stage has its seconds, the peak of owned memory (anonymous plus shared), and the peak of file cache
    by itself, of the client scope and of every server container added at one tick. `trace` is every reading, `[seconds from the start, owned MiB, file MiB]`: one per second, and
    every second one is dropped when it reaches `TRACE_MAX`, so that a long load keeps a bounded trace."""

    TRACE_MAX = 4096
    HARNESS = ("prepare", "check")
    EMPTY_S = 0.005

    def __init__(self, server_names=None, served=False, **kw):
        """`server_names()` gives the names of the servers' containers now (None for one that does not run): a load starts them after the meter has begun, and may start one after another.
        `served`: the engine runs in a container, so a reading with none of them (before it starts, between two) is no reading of the engine."""
        super().__init__(**kw)
        self._server_names, self._served = server_names or (lambda: []), served
        self.stages, self.trace, self._every, self._ticks = [], [], 1, 0
        self._t0 = self._stage_t0 = time.perf_counter()
        self._name = "prepare"
        self._resumed = False
        self._stage_lock = threading.RLock()  # a mark and the sampling thread do not mix the peaks of two stages

    def _resolve(self):
        """Look up the container ids that are not known. Only the sampling thread does it, outside the lock: `docker inspect` takes time, and a mark sits inside the clock of a load."""
        for name in [n for n in self._server_names() if n]:
            with self.lock:
                cid = self.names.get(name)
            if not cid or not self._container_dir(cid):
                cid = self._inspect(name)
                with self.lock:
                    self.names[name] = cid

    def _dirs(self):
        now = [n for n in self._server_names() if n]
        with self.lock:
            self.names = {n: self.names.get(n, "") for n in now}  # a container of this load that is gone is forgotten
            cids = list(self.names.values())
        return [d for d in (self._container_dir(c) for c in cids if c) if d]

    def _loop(self):
        """As the meter of a cell, but ten times a second until the first reading: the container of a served engine starts after the meter, and a small load can end within a second."""
        while not self._stop.wait(self.period_s if self.samples else min(self.period_s, 0.1)):
            self.sample()

    def read_now(self):
        v = super().read_now()
        return None if self._served and not self.names else v

    def sample(self):
        t0 = time.perf_counter()
        self._resolve()
        self.cost_s += time.perf_counter() - t0
        self._read()

    def _read(self):
        with self._stage_lock:
            t0 = time.perf_counter()
            v = self.read_now()
            if v:
                self.owned = v[0] if self.owned is None else max(self.owned, v[0])
                self.file = v[1] if self.file is None else max(self.file, v[1])
                self.samples += 1
                if self._ticks % self._every == 0:
                    self.trace.append([round(t0 - self._t0, 1), round(v[0]), round(v[1])])
                    if len(self.trace) >= self.TRACE_MAX:
                        self.trace, self._every = self.trace[::2], self._every * 2
                self._ticks += 1
            self.cost_s += time.perf_counter() - t0

    def _close_stage(self):
        if self._resumed and self.owned is None and time.perf_counter() - self._stage_t0 < self.EMPTY_S:
            return  # two marks in a row, with no work between: no stage, and no reading of what the step of the harness left
        self._read()  # the level at the end of the stage
        now = time.perf_counter()
        self.stages.append(
            {
                "stage": self._name,
                "s": round(now - self._stage_t0, 3),
                "mem_owned_mib": None if self.owned is None else round(self.owned, 1),
                "mem_file_mib": None if self.file is None else round(self.file, 1),
            }
        )
        self._stage_t0 = now

    def stage(self, name, resumed=False):
        """`resumed`: back to a stage after a step of the harness; no reading is taken at once, which would be what that step left, and it is dropped when the next mark follows directly."""
        with self._stage_lock:
            if name == self._name:
                return
            self._close_stage()
            self._name, self._resumed = name, resumed
            self.owned = self.file = None
            if not resumed:
                self._read()

    def stop_stages(self):
        """End the last stage and the thread. The fields of the load's record."""
        self._stop.set()
        if self._t:
            self._t.join(timeout=5)
        with self._stage_lock:
            self._close_stage()
        if all(
            s["stage"] in self.HARNESS for s in self.stages
        ):  # a load with no mark: its peak is that of the whole load, never missing
            self.stages[0]["stage"] = "data"
        engine = [s for s in self.stages if s["stage"] not in self.HARNESS]
        owned = [s["mem_owned_mib"] for s in engine if s["mem_owned_mib"] is not None]
        return {
            "load_mem_owned_mib": max(owned) if owned else None,
            "load_stages": self.stages,
            "load_mem_unread_s": round(sum(s["s"] for s in engine if s["mem_owned_mib"] is None), 3),
            "load_mem_trace": self.trace,
            "load_mem_source": "cgroup" if self.client_dir else "proc",
            "load_mem_sampler_cost_s": round(self.cost_s, 4),
        }


def stage_peaks(record):
    """{stage: its highest owned memory in MiB, or None when it ran and no reading was possible} of the database's own stages of a load record; a stage
    that a load entered more than once counts once."""
    peaks = {}
    for s in record.get("load_stages") or []:
        if s["stage"] not in StageMeter.HARNESS:
            seen = [m for m in (peaks.get(s["stage"]), s["mem_owned_mib"]) if m is not None]
            peaks[s["stage"]] = max(seen) if seen else None
    return peaks


STAGES = None  # the StageMeter of this load, set by the step that loads; None in every other process


def start_stages(**kw):
    global STAGES
    if STAGES is not None:
        STAGES.stop_stages()  # an earlier load of this process that wrote no record
    STAGES = StageMeter(**kw).start()
    return STAGES


def stage_fields():
    """The stages of the load that ends now, for its record; {} when no load was measured."""
    global STAGES
    meter, STAGES = STAGES, None
    return meter.stop_stages() if meter is not None else {}


def resume(name):
    """Go back to a stage of the load after a step of the harness (`StageMeter.stage`, `resumed`)."""
    if STAGES is not None:
        STAGES.stage(name, resumed=True)


def aside(name, fn):
    """Run a step of the harness inside a load, a count of what is stored (`check`) or a file it writes (`prepare`), in a stage of its own, and go on in the stage before it."""
    before = STAGES._name if STAGES is not None else None
    stage(name)
    try:
        return fn()
    finally:
        if before is not None:
            resume(before)


def stage(name):
    """A load marks the start of its next stage: `data` where its clock starts, `index` before it builds the indexes of loaded data (the segment merge of a text index too), `finish` before
    the work after them (ANALYZE, VACUUM, a checkpoint), `check` before the harness reads back what was stored.
    Nothing when no load is measured."""
    if STAGES is not None:
        STAGES.stage(name)
