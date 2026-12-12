"""One way to measure the memory peak of a cell run, shared by the vector lane driver and the table_driver of the other six lanes (humemai/mmdbbench#378).

A run's peak is the `memory.peak` of the cgroup scope the queue put it in (the client process, its children and every thread: a client's maxrss misses
children and threads) plus, for a served engine, the peak of the engine's own Docker container, because the user scope does not contain dockerd's
containers. The queue needs 1.2 times this figure in the timed pass; a cell with no figure keeps the lane cap."""

import subprocess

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


def cgroup_peak_mib(pid, proc_root="/proc", cgroup_root=CGROUP_ROOT):
    """Peak memory in MiB of the cgroup (scope) that process `pid` is in, from `memory.peak`; None when it cannot be read (no cgroup v2, no scope)."""
    line = _read(f"{proc_root}/{pid}/cgroup")
    if not line:
        return None
    for ln in line.splitlines():
        if ln.startswith("0::"):
            return _mib(_read(cgroup_root + ln[3:] + "/memory.peak"))
    return None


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


def run_peak_mib(cgroup_mib, container_mib):
    """The peak of one run: its cgroup peak plus its container's own peak. A missing reading adds nothing; with neither reading there is no figure (None)."""
    parts = [x for x in (cgroup_mib, container_mib) if x is not None]
    return sum(parts) if parts else None


class Watch:
    """The running maximum of the cgroup peak of one run, read at every `poll`. `memory.peak` only grows, so the last reading before the run ends is its
    peak (a lower bound by the last poll)."""

    def __init__(self, pid, read=cgroup_peak_mib):
        self.pid, self.read, self.peak_mib = pid, read, None

    def poll(self):
        m = self.read(self.pid)
        if m is not None:
            self.peak_mib = m if self.peak_mib is None else max(self.peak_mib, m)
        return self.peak_mib
