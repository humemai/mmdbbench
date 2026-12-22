"""One way to measure the memory peak of a cell run, shared by the vector lane driver and the table_driver of the other six lanes (humemai/mmdbbench#378).

A run's peak is the `memory.peak` of the cgroup scope the queue put it in (the client process, its children and every thread: a client's maxrss misses
children and threads) plus, for a served engine, the peak of the engine's own Docker container, because the user scope does not contain dockerd's
containers. The queue needs 1.2 times this figure in the timed pass; a cell with no figure keeps the lane cap."""

import subprocess
import time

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


def container_peak_by_name_mib(name, run=subprocess.run, cgroup_root=CGROUP_ROOT):
    """`container_peak_mib` of a running container given by name (one `docker inspect` for its id); None when it is gone or unreadable."""
    try:
        p = run(["docker", "inspect", "-f", "{{.Id}}", name], capture_output=True, text=True)
    except OSError:
        return None
    cid = (p.stdout or "").strip()
    return None if p.returncode or not cid else container_peak_mib(cid, cgroup_root)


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
