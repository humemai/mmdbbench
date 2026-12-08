"""Covariates recorded for every run (PREREG-vector-lane.md section 7): temperature, throttle counts, available memory, bytes read and written.

They describe a run and void nothing; no verdict reads them. Every reader returns None when the host does not expose the file.
"""
import glob
import os
import threading
import time


def parse_meminfo_available_mib(text):
    for line in text.splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1024.0
    return None


def parse_proc_io(text):
    out = {}
    for line in text.splitlines():
        k, _, v = line.partition(":")
        out[k.strip()] = int(v)
    return out


def parse_cpu_busy(text):
    """{cpu index: (busy jiffies, total jiffies)} from /proc/stat text."""
    out = {}
    for line in text.splitlines():
        p = line.split()
        if p and p[0].startswith("cpu") and p[0] != "cpu":
            v = [int(x) for x in p[1:]]
            idle = v[3] + (v[4] if len(v) > 4 else 0)
            out[int(p[0][3:])] = (sum(v) - idle, sum(v))
    return out


def busy_cores(before, after, cpus):
    """Mean number of busy cores over the cpus between two parse_cpu_busy snapshots."""
    tot = 0.0
    for c in cpus:
        if c in before and c in after:
            dt = after[c][1] - before[c][1]
            if dt > 0:
                tot += (after[c][0] - before[c][0]) / dt
    return tot


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def package_temp_c():
    best = None
    for z in glob.glob("/sys/class/thermal/thermal_zone*"):
        if (_read(os.path.join(z, "type")) or "").strip() == "x86_pkg_temp":
            v = _read(os.path.join(z, "temp"))
            if v:
                best = int(v) / 1000.0
    return best


def throttle_ms():
    """Total time the package has been throttled, in ms (a counter: take the difference over a run), or None."""
    v = _read("/sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_total_time_ms")
    try:
        return int(v) if v else None
    except ValueError:
        return None


def cgroup_peak_mib(pid):
    """Peak memory in MiB of the cgroup (scope) that process `pid` is in, from `memory.peak`; None when it cannot be read (no cgroup v2, no scope)."""
    line = _read(f"/proc/{pid}/cgroup")
    if not line:
        return None
    for ln in line.splitlines():
        if ln.startswith("0::"):
            v = _read("/sys/fs/cgroup" + ln[3:] + "/memory.peak")
            try:
                return int(v) / 1048576.0 if v else None
            except ValueError:
                return None
    return None


def throttle_counts():
    total = 0
    seen = False
    for p in glob.glob("/sys/devices/system/cpu/cpu*/thermal_throttle/*_throttle_count"):
        v = _read(p)
        if v:
            total += int(v)
            seen = True
    return total if seen else None


class Sampler:
    """Samples every `period` seconds on a thread: lowest MemAvailable and highest package temperature."""

    def __init__(self, period=2.0):
        self.period = period
        self._stop = threading.Event()
        self.min_avail_mib = None
        self.max_temp_c = None

    def _loop(self):
        while not self._stop.is_set():
            m = parse_meminfo_available_mib(_read("/proc/meminfo") or "")
            if m is not None:
                self.min_avail_mib = m if self.min_avail_mib is None else min(self.min_avail_mib, m)
            t = package_temp_c()
            if t is not None:
                self.max_temp_c = t if self.max_temp_c is None else max(self.max_temp_c, t)
            self._stop.wait(self.period)

    def start(self):
        self._io0 = parse_proc_io(_read("/proc/self/io") or "") if _read("/proc/self/io") else {}
        self._thr0 = throttle_counts()
        self._t = threading.Thread(target=self._loop, daemon=True)
        self._t.start()
        return self

    def stop(self):
        self._stop.set()
        self._t.join(timeout=5)
        io1 = parse_proc_io(_read("/proc/self/io") or "") if _read("/proc/self/io") else {}
        thr1 = throttle_counts()
        return {"min_mem_available_mib": self.min_avail_mib, "max_package_temp_c": self.max_temp_c,
                "throttle_count_delta": (thr1 - self._thr0) if (thr1 is not None and self._thr0 is not None) else None,
                "client_read_bytes": (io1.get("read_bytes", 0) - self._io0.get("read_bytes", 0)) if io1 else None,
                "client_write_bytes": (io1.get("write_bytes", 0) - self._io0.get("write_bytes", 0)) if io1 else None}


def temperature_gate(limit_c=70.0, wait_s=900.0, read=package_temp_c, sleep=time.sleep, now=time.time):
    """Wait until the package is at or under limit_c, at most wait_s. Returns (passed, last reading)."""
    end = now() + wait_s
    while True:
        t = read()
        if t is None or t <= limit_c:
            return True, t
        if now() >= end:
            return False, t
        sleep(5.0)
