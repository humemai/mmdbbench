#!/usr/bin/env python3
"""Side log for the refresh A/B. Every 2 s:
  - 1-minute load, scaling_cur_freq of cpus 0-3 (kHz), ACPI platform profile,
    every running container's name (coordinator, 2026-10-04 15:16);
  - busy/total jiffies of cpus 0-3 and the CPU time of our refresh-ab
    containers, so foreign CPU on cores 0-3 = d(busy 0-3) - d(our usage)
    (from 06:18:23Z);
  - memory pressure (coordinator, 2026-10-04 16:25, from the dense_int8_tiny
    boundary): /proc/pressure/memory some/full total (us), /proc/vmstat
    pswpin/pswpout, MemAvailable (kB), and each refresh-ab container's own
    cgroup memory.pressure some/full total (us).
  - thermal (coordinator, 2026-10-04 17:07, from the re-run pass): x86_pkg_temp
    and cpu0-3 core/package throttle counts and total throttled ms.
Runs pinned to cores 12-15 (taskset) so it never shares the timed cores.
Deadline 8 h."""
import json
import os
import subprocess
import time
from datetime import datetime, timezone

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "side_env.jsonl")
end = time.time() + 8 * 3600


def rd(p):
    try:
        return open(p).read().strip()
    except OSError:
        return None


def stat_0_3():
    out = {}
    for line in open("/proc/stat"):
        f = line.split()
        if f[0] in ("cpu0", "cpu1", "cpu2", "cpu3"):
            v = list(map(int, f[1:]))
            idle = v[3] + v[4]                              # idle + iowait
            out[f[0]] = [sum(v[:8]) - idle, sum(v[:8])]     # busy, total jiffies
    return out


def psi(text):
    """'some avg10=.. total=N\\nfull ... total=M' -> {'some_total_us': N, 'full_total_us': M}"""
    out = {}
    for line in (text or "").splitlines():
        f = line.split()
        if f and f[0] in ("some", "full"):
            for kv in f[1:]:
                if kv.startswith("total="):
                    out[f"{f[0]}_total_us"] = int(kv[6:])
    return out


def vmstat():
    want = {"pswpin", "pswpout"}
    out = {}
    for line in open("/proc/vmstat"):
        k, v = line.split()
        if k in want:
            out[k] = int(v)
    return out


def _pkg_zone():
    import glob
    for z in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
        if rd(f"{z}/type") == "x86_pkg_temp":
            return z
    return None


PKG_ZONE = _pkg_zone()


def thermal():
    """x86_pkg_temp (millidegrees C) and cpu0-3 thermal_throttle counters
    (coordinator, 2026-10-04 17:07: the package was at 98 C and throttling)."""
    out = {"pkg_temp_mC": int(rd(f"{PKG_ZONE}/temp") or 0) if PKG_ZONE else None}
    for c in range(4):
        base = f"/sys/devices/system/cpu/cpu{c}/thermal_throttle"
        out[f"cpu{c}"] = {k: int(rd(f"{base}/{k}") or 0) for k in (
            "core_throttle_count", "package_throttle_count",
            "core_throttle_total_time_ms", "package_throttle_total_time_ms")}
    return out


def mem_available_kb():
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            return int(line.split()[1])
    return None


while time.time() < end:
    rec = {"ts": datetime.now(timezone.utc).isoformat(),
           "load1": float(rd("/proc/loadavg").split()[0]),
           "freq_khz_0_3": [int(rd(f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_cur_freq") or 0)
                            for c in range(4)],
           "profile": rd("/sys/firmware/acpi/platform_profile"),
           "stat_0_3": stat_0_3(),
           "psi_mem": psi(rd("/proc/pressure/memory")),
           "vmstat": vmstat(),
           "mem_available_kb": mem_available_kb(),
           "thermal": thermal()}
    try:
        rec["containers"] = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True,
                                           text=True, timeout=10).stdout.split()
        ids = subprocess.run(["docker", "ps", "-q", "--no-trunc", "--filter", "label=refresh-ab=1"],
                             capture_output=True, text=True, timeout=10).stdout.split()
        rf, rfp = {}, {}
        for i in ids:
            base = f"/sys/fs/cgroup/system.slice/docker-{i}.scope"
            t = rd(f"{base}/cpu.stat")
            if t:
                rf[i[:12]] = int(t.split("\n")[0].split()[1])   # usage_usec
            p = psi(rd(f"{base}/memory.pressure"))
            if p:
                rfp[i[:12]] = p
        rec["rf_usage_usec"] = rf
        rec["rf_mem_psi"] = rfp
    except Exception as e:  # noqa: BLE001
        rec["containers"] = f"error {e}"
    with open(OUT, "a") as f:
        f.write(json.dumps(rec) + "\n")
    time.sleep(2)
