"""Per-run records for the P-core slot (HUNT-PLAN.md: memory budget, throttling, swap).

run_measured(cmd, limit_bytes, label, log_path) waits until MemAvailable minus the
run's memory limit is at least 8 GiB (and the running containers' limits plus this
one stay at or below 20 GiB), re-checking every minute with a deadline, then runs
cmd and returns a record with: power profile, cores 0-3 cpuinfo_avg_freq sampled
every second during the run, load average, x86_pkg_temp, the deltas of
core_throttle_count and package_throttle_count on cores 0-3, and the deltas of
/proc/pressure/memory "some total" and pswpin, and the suspend time (CLOCK_BOOTTIME minus
CLOCK_MONOTONIC, before against after; added 2026-10-04 ~18:30 KST: a run with more than 1 s
of suspend is re-run, its memory peak still valid). A run with any memory stall or
swap-in is re-run (up to `tries` attempts); every attempt is kept in the record.
The driver itself should run on cores 12-15.

Deviation (2026-10-04, recorded in SUMMARY.md): the laptop's swap was 100% used for the
whole session and every run saw host-wide swap-in (8 to 199 pages per 10 s run) and
stalls of 0 to 164 us in /proc/pressure/memory, on every retry, so a literal "no stall,
no swap-in" never held. A run is therefore re-run when the stall is material: the run's
OWN cgroup reports any memory stall (own_stall callback), or the host stall exceeds
max(1 ms, 0.01% of the run's wall time), or host swap-in exceeds 1,000 pages (4 MiB).
"strict_clean" keeps the literal rule's verdict on every record.
"""
import json
import os
import subprocess
import threading
import time

CORES = (0, 1, 2, 3)
GiB = 1024 ** 3


def _read(path):
    with open(path) as f:
        return f.read().strip()


def _pkg_zone():
    base = "/sys/class/thermal"
    for z in sorted(os.listdir(base)):
        p = os.path.join(base, z, "type")
        if os.path.exists(p) and _read(p) == "x86_pkg_temp":
            return os.path.join(base, z, "temp")
    return None


PKG = _pkg_zone()


def meminfo():
    d = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":")
            d[k] = int(v.split()[0]) * 1024
    return d


def container_limits():
    ids = subprocess.run(["docker", "ps", "-q"], capture_output=True, text=True).stdout.split()
    if not ids:
        return 0
    out = subprocess.run(
        ["docker", "inspect", "--format", "{{.HostConfig.Memory}}", *ids], capture_output=True, text=True
    ).stdout.split()
    return sum(int(x) for x in out)


def wait_for_memory(limit, log, deadline_s=8 * 3600):
    t0 = time.time()
    while True:
        avail = meminfo()["MemAvailable"]
        lims = container_limits()
        if avail - limit >= 8 * GiB and lims + limit <= 20 * GiB:
            return {"mem_available_gib": round(avail / GiB, 2), "container_limits_gib": round(lims / GiB, 2),
                    "waited_s": round(time.time() - t0)}
        log(f"WAIT {time.strftime('%H:%M:%S')} MemAvailable {avail / GiB:.1f} GiB, run limit {limit / GiB:.0f} GiB, "
            f"container limits {lims / GiB:.1f} GiB")
        if time.time() - t0 > deadline_s:
            raise SystemExit("memory budget not met within the deadline")
        time.sleep(60)


def snap():
    psi_some = None
    with open("/proc/pressure/memory") as f:
        for line in f:
            if line.startswith("some"):
                psi_some = int(line.split("total=")[1])
    pswpin = None
    with open("/proc/vmstat") as f:
        for line in f:
            if line.startswith("pswpin "):
                pswpin = int(line.split()[1])
    return {
        "t": time.time(),
        "load": _read("/proc/loadavg").split()[:3],
        "pkg_temp_c": int(_read(PKG)) / 1000 if PKG else None,
        "core_thr": [int(_read(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_count")) for c in CORES],
        "pkg_thr": [int(_read(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/package_throttle_count")) for c in CORES],
        "psi_some_us": psi_some,
        "pswpin": pswpin,
    }


class Sampler(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.stop = threading.Event()
        self.freq = []
        self.temp = []

    def run(self):
        while not self.stop.wait(1.0):
            try:
                self.freq.append([int(_read(f"/sys/devices/system/cpu/cpu{c}/cpufreq/cpuinfo_avg_freq")) for c in CORES])
                if PKG:
                    self.temp.append(int(_read(PKG)) / 1000)
            except OSError:
                pass


def power_profile():
    try:
        return subprocess.run(["powerprofilesctl", "get"], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception as e:  # recorded, not fatal
        return f"error: {e}"


def sleep_offset():
    """CLOCK_BOOTTIME minus CLOCK_MONOTONIC: grows only while the machine is suspended (lid closed on battery)."""
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()


def _one(cmd, log_path, env, timeout):
    prof = power_profile()
    off0 = sleep_offset()
    a = snap()
    s = Sampler()
    s.start()
    with open(log_path, "w") as logf:
        p = subprocess.run(cmd, stdout=logf, stderr=subprocess.STDOUT, env=env, timeout=timeout)
    s.stop.set()
    s.join()
    b = snap()
    off1 = sleep_offset()
    with open(log_path) as f:
        lines = f.read().splitlines()
    results = [json.loads(l[len("RESULT "):]) for l in lines if l.startswith("RESULT ")]
    freq_mean = [round(sum(col) / len(col) / 1000) for col in zip(*s.freq)] if s.freq else None
    return {
        "rc": p.returncode,
        "power_profile": prof,
        "wall_s": round(b["t"] - a["t"], 2),
        "load_start": a["load"],
        "load_end": b["load"],
        "freq_mhz_mean_0_3": freq_mean,
        "freq_samples": len(s.freq),
        "pkg_temp_start_c": a["pkg_temp_c"],
        "pkg_temp_max_c": max(s.temp) if s.temp else None,
        "pkg_temp_end_c": b["pkg_temp_c"],
        "core_thr_delta": [y - x for x, y in zip(a["core_thr"], b["core_thr"])],
        "pkg_thr_delta": [y - x for x, y in zip(a["pkg_thr"], b["pkg_thr"])],
        "psi_some_delta_us": b["psi_some_us"] - a["psi_some_us"],
        "pswpin_delta": b["pswpin"] - a["pswpin"],
        "results": results,
        "log": log_path,
        "suspended_s": round(off1 - off0, 3),
    }


def run_measured(cmd, limit_bytes, label, log_path, log=print, env=None, tries=3, timeout=3600, own_stall=None):
    attempts = []
    for k in range(tries):
        budget = wait_for_memory(limit_bytes, log)
        path = log_path if k == 0 else log_path.replace(".log", f".retry{k}.log")
        rec = _one(cmd, path, env, timeout)
        rec.update(budget)
        rec["label"] = label
        rec["attempt"] = k
        rec["started"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - rec["wall_s"]))
        attempts.append(rec)
        rec["strict_clean"] = rec["psi_some_delta_us"] == 0 and rec["pswpin_delta"] == 0
        own = own_stall(rec) if own_stall else None
        rec["own_stall_us"] = own
        # A suspend during the run (coordinator, 2026-10-04): its timing is void and it is re-run; a memory peak
        # taken across it stays valid and is noted.
        rec["slept"] = rec["suspended_s"] > 1.0
        clean = (not rec["slept"] and (own is None or own == 0)
                 and rec["psi_some_delta_us"] <= max(1000, rec["wall_s"] * 1e6 * 1e-4)
                 and rec["pswpin_delta"] <= 1000)
        rec["clean"] = clean
        log(f"{label} attempt {k} rc={rec['rc']} wall={rec['wall_s']}s clean={clean} strict={rec['strict_clean']} own={own} "
            f"suspended={rec['suspended_s']}s "
            f"psi={rec['psi_some_delta_us']}us pswpin={rec['pswpin_delta']} freq={rec['freq_mhz_mean_0_3']} "
            f"temp_max={rec['pkg_temp_max_c']} load={rec['load_end'][0]}")
        if clean or rec["rc"] != 0:
            break
    return attempts
