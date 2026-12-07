#!/usr/bin/env python3
"""Per-run host telemetry for laptop timing runs on cores 6-7, or the cores in HW_CPUS (e.g. "4,5") (HUNT-PLAN operating rules).

    hw.py snap                 -> one JSON object on stdout (state now)
    hw.py sample OUT INTERVAL  -> append "t freq6 freq7 pkgC" lines to OUT until killed
    hw.py diff BEFORE AFTER SAMPLES -> JSON summary of one run (deltas, means, flags)
"""
import json
import subprocess
import sys
import os
import time

CPUS = tuple(int(c) for c in os.environ.get("HW_CPUS", "6,7").split(","))


def rd(p, default=None):
    try:
        with open(p) as f:
            return f.read().strip()
    except OSError:
        return default


def pkg_zone():
    import glob
    for z in glob.glob("/sys/class/thermal/thermal_zone*"):
        if rd(z + "/type") == "x86_pkg_temp":
            return z
    return None


PKG = pkg_zone()


def snap():
    s = {"wall": time.time(),
         "boot_minus_mono": round(time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic(), 3),
         "power": subprocess.run(["powerprofilesctl", "get"], capture_output=True, text=True).stdout.strip(),
         "load": rd("/proc/loadavg").split()[:3],
         "pkg_c": int(rd(PKG + "/temp")) / 1000 if PKG else None}
    for c in CPUS:
        b = f"/sys/devices/system/cpu/cpu{c}"
        s[f"freq{c}_khz"] = int(rd(b + "/cpufreq/cpuinfo_avg_freq", "0"))
        s[f"core_thr{c}"] = int(rd(b + "/thermal_throttle/core_throttle_count", "0"))
        s[f"pkg_thr{c}"] = int(rd(b + "/thermal_throttle/package_throttle_count", "0"))
    for line in rd("/proc/pressure/memory").splitlines():
        if line.startswith("some"):
            s["psi_mem_some_total_us"] = int(line.split("total=")[1])
    for line in rd("/proc/vmstat").splitlines():
        k, v = line.split()
        if k in ("pswpin", "pswpout"):
            s[k] = int(v)
    for line in rd("/proc/meminfo").splitlines():
        if line.startswith("MemAvailable"):
            s["memavail_kb"] = int(line.split()[1])
    return s


def cgroup_line(cid):
    """The container's own memory and CPU pressure totals and memory peak (cgroup v2), or None."""
    if not cid:
        return None
    base = f"/sys/fs/cgroup/system.slice/docker-{cid}.scope"
    mem, cpu, peak = rd(base + "/memory.pressure"), rd(base + "/cpu.pressure"), rd(base + "/memory.peak")
    if mem is None:
        return None
    tot = lambda t: int(t.splitlines()[0].split("total=")[1])  # noqa: E731
    return f"{tot(mem)} {tot(cpu)} {peak}"


def sample(out, interval, container=None):
    cid = None
    with open(out, "a") as f:
        while True:
            if container and not cid:
                cid = subprocess.run(["docker", "inspect", "-f", "{{.Id}}", container], capture_output=True,
                                     text=True).stdout.strip() or None
            f.write("%.1f %s %s %s\n" % (time.time(), rd(f"/sys/devices/system/cpu/cpu{CPUS[0]}/cpufreq/cpuinfo_avg_freq"),
                                       rd(f"/sys/devices/system/cpu/cpu{CPUS[1]}/cpufreq/cpuinfo_avg_freq"),
                                       int(rd(PKG + "/temp")) / 1000 if PKG else "na"))
            cg = cgroup_line(cid)
            if cg:
                f.write(f"CG {cg}\n")
            f.flush()
            time.sleep(interval)


def diff(b, a, samples):
    b, a = json.load(open(b)), json.load(open(a))
    f6, f7, temps = [], [], []
    cg = None
    for line in open(samples):
        p = line.split()
        if p and p[0] == "CG":
            cg = p[1:]
        elif len(p) == 4:
            f6.append(int(p[1]))
            f7.append(int(p[2]))
            temps.append(float(p[3]))
    mean = lambda l: round(sum(l) / len(l)) if l else None  # noqa: E731
    d = {"power_before": b["power"], "power_after": a["power"], "load_before": b["load"], "load_after": a["load"],
         "pkg_c_before": b["pkg_c"], "pkg_c_after": a["pkg_c"], "pkg_c_max": max(temps) if temps else None,
         f"freq{CPUS[0]}_mean_mhz": (mean(f6) or 0) // 1000, f"freq{CPUS[1]}_mean_mhz": (mean(f7) or 0) // 1000,
         "n_samples": len(f6),
         "core_thr_delta": sum(a[f"core_thr{c}"] - b[f"core_thr{c}"] for c in CPUS),
         "pkg_thr_delta": sum(a[f"pkg_thr{c}"] - b[f"pkg_thr{c}"] for c in CPUS),
         "psi_mem_some_delta_us": a["psi_mem_some_total_us"] - b["psi_mem_some_total_us"],
         "pswpin_delta": a["pswpin"] - b["pswpin"],
         "boot_minus_mono_before": b["boot_minus_mono"], "boot_minus_mono_after": a["boot_minus_mono"],
         "memavail_kb_before": b["memavail_kb"], "wall_s": round(a["wall"] - b["wall"], 1)}
    if cg:  # the container's own cgroup, last sample before it exited
        d["cg_mem_some_us"], d["cg_cpu_some_us"], d["cg_mem_peak_mib"] = int(cg[0]), int(cg[1]), int(cg[2]) >> 20
    d["slept"] = abs(a["boot_minus_mono"] - b["boot_minus_mono"]) > 0.05
    flags = []
    if d["slept"]:
        flags.append("SLEPT-rerun")
    if d["pswpin_delta"] > 0:
        flags.append("host-swapin")
    if d["psi_mem_some_delta_us"] > 0:
        flags.append("host-memstall")
    if d.get("cg_mem_some_us", 0) > 1000:
        flags.append("CONTAINER-memstall")
    if d["core_thr_delta"] or d["pkg_thr_delta"]:
        flags.append("throttled")
    if d["power_before"] != "balanced" or d["power_after"] != "balanced":
        flags.append("power-profile")
    d["flags"] = flags
    return d


if __name__ == "__main__":
    if sys.argv[1] == "snap":
        print(json.dumps(snap()))
    elif sys.argv[1] == "sample":
        sample(sys.argv[2], float(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else None)
    elif sys.argv[1] == "diff":
        print(json.dumps(diff(sys.argv[2], sys.argv[3], sys.argv[4])))
