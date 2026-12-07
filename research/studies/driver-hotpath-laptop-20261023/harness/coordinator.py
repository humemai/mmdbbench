#!/usr/bin/env python3
"""Interleaved runner for the protocol audit: repetition r runs every route once (one fresh client process each, pinned to one P core)
in an order rotated by r, against one running ArcadeDB container pinned to the other P cores. Every run is bracketed by condition
readings (throttle counters, other agents' CPU use on the P cores, memory stall, swap-in, power profile, sleep); a run that was not
clean is kept under its own attempt number and repeated (ATTEMPTS, default 3). Before each run it waits (up to WAIT_S) for the P cores
to be quiet. ASCII only.

usage: coordinator.py OUTDIR REPS ROUTES [--client-cpu 0] [--server-cpus 1-3] [--first-rep 1] [-- extra client_run.py args]
"""
import json
import os
import resource
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NAME = "driver-profile-arcadedb"
ATTEMPTS = int(os.environ.get("ATTEMPTS", "3"))
WAIT_S = int(os.environ.get("WAIT_S", "900"))
QUIET_CORES = float(os.environ.get("QUIET_CORES", "0.12"))     # foreign busy cores allowed on the P cores
MIN_MEM_MB = int(os.environ.get("MIN_MEM_MB", "6000"))
THROTTLE_QUIET = int(os.environ.get("THROTTLE_QUIET", "2"))   # package throttle events allowed in the 2 s quiet window
THROTTLE_RUN = int(os.environ.get("THROTTLE_RUN", "5"))       # package throttle events allowed during one run
SWAPIN_PAGES = int(os.environ.get("SWAPIN_PAGES", "2000"))   # pages swapped in (system wide) allowed during one run


def rd(p):
    try:
        return open(p).read().strip()
    except Exception:
        return ""


def cpu_ticks(cpus):
    tot = 0
    for ln in open("/proc/stat"):
        f = ln.split()
        if f[0] in ["cpu%d" % c for c in cpus]:
            v = [int(x) for x in f[1:9]]
            tot += v[0] + v[1] + v[2] + v[5] + v[6] + v[7]
    return tot / os.sysconf("SC_CLK_TCK")


def memavail_mb():
    for ln in open("/proc/meminfo"):
        if ln.startswith("MemAvailable"):
            return int(ln.split()[1]) // 1024
    return 0


def vm(key):
    for ln in open("/proc/vmstat"):
        if ln.startswith(key + " "):
            return int(ln.split()[1])
    return 0


def mem_some_us():
    for ln in open("/proc/pressure/memory"):
        if ln.startswith("some"):
            return int(ln.split("total=")[1])
    return 0


def pkg_temp():
    for z in range(0, 20):
        if rd("/sys/class/thermal/thermal_zone%d/type" % z) == "x86_pkg_temp":
            try:
                return int(rd("/sys/class/thermal/thermal_zone%d/temp" % z)) / 1000.0
            except Exception:
                return None
    return None


def throttle(cpus):
    out = []
    for c in cpus:
        b = "/sys/devices/system/cpu/cpu%d/thermal_throttle/" % c
        out.append((int(rd(b + "core_throttle_count") or 0), int(rd(b + "package_throttle_count") or 0)))
    return out


def cg_cpu_us(cgstat):
    for ln in open(cgstat):
        if ln.startswith("usage_usec"):
            return int(ln.split()[1])
    return 0


def cond(cpus, cgstat):
    return dict(t=time.time(), busy=cpu_ticks(cpus), thr=throttle(cpus), mem=mem_some_us(), swp=vm("pswpin"),
                boot=time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic(),
                prof=subprocess.run(["powerprofilesctl", "get"], capture_output=True, text=True).stdout.strip(),
                avail_mb=memavail_mb(), temp=pkg_temp(), load=rd("/proc/loadavg").split()[:3],
                freq=[rd("/sys/devices/system/cpu/cpu%d/cpufreq/cpuinfo_avg_freq" % c) for c in cpus],
                srv_us=cg_cpu_us(cgstat))


def pkg_thr():
    return int(rd("/sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_count") or 0)


def wait_quiet(cpus, cgstat):
    """Wait until the P cores carry no foreign work (this container idle, no client running) and memory is available. Returns the waited seconds and a note."""
    t0 = time.time()
    note = ""
    while True:
        a = cpu_ticks(cpus); s0 = cg_cpu_us(cgstat); t = time.time(); th0 = pkg_thr()
        time.sleep(2.0)
        b = cpu_ticks(cpus); s1 = cg_cpu_us(cgstat); dt = time.time() - t; th = pkg_thr() - th0
        foreign = max(0.0, (b - a) - (s1 - s0) / 1e6) / dt
        mem = memavail_mb()
        if foreign <= QUIET_CORES and mem >= MIN_MEM_MB and th <= THROTTLE_QUIET:
            return time.time() - t0, note
        note = "waiting: foreign=%.2f cores mem=%dMB throttle+%d/2s" % (foreign, mem, th)
        if time.time() - t0 > WAIT_S:
            return time.time() - t0, "GAVE UP WAITING (" + note + ")"
        time.sleep(8)


def main():
    out, reps, routes = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(",")
    rest = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    client_cpu, server_cpus, first = "0", "1-3", 1
    argv = sys.argv[4:sys.argv.index("--")] if "--" in sys.argv else sys.argv[4:]
    for i, a in enumerate(argv):
        if a == "--client-cpu": client_cpu = argv[i + 1]
        if a == "--server-cpus": server_cpus = argv[i + 1]
        if a == "--first-rep": first = int(argv[i + 1])
    os.makedirs(out, exist_ok=True)
    cid = subprocess.run(["docker", "inspect", NAME, "--format", "{{.Id}}"], capture_output=True, text=True, check=True).stdout.strip()
    cgstat = "/sys/fs/cgroup/system.slice/docker-%s.scope/cpu.stat" % cid
    subprocess.run(["docker", "update", "--cpuset-cpus", server_cpus, NAME], check=True, stdout=subprocess.DEVNULL)
    cpus = [int(c) for c in (client_cpu + "," + server_cpus).replace("-", ",").split(",")]
    lo, hi = min(cpus), max(cpus)
    pcpus = list(range(lo, hi + 1))
    runs = open(os.path.join(out, "runs.jsonl"), "a")
    for rep in range(first, first + reps):
        k = (rep - 1) % len(routes)
        order = routes[k:] + routes[:k]
        for route in order:
            for attempt in range(1, ATTEMPTS + 1):
                waited, note = wait_quiet(pcpus, cgstat)
                c0 = cond(pcpus, cgstat); ru0 = resource.getrusage(resource.RUSAGE_CHILDREN); t0 = time.time()
                env = dict(os.environ)
                if "_branch" in route:
                    env["DRIVER_SRC"] = os.environ.get("BRANCH_SRC", os.path.expanduser("~/wt-drivers-profile/python/packages/driver"))
                cmd = ["taskset", "-c", client_cpu, os.path.join(ROOT, "uvpy.sh"), os.path.join(HERE, "client_run.py"), route, str(rep), cgstat,
                       "--rawdir", os.path.join(out, "raw-a%d" % attempt)] + rest
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=3600, env=env)
                wall = time.time() - t0
                ru1 = resource.getrusage(resource.RUSAGE_CHILDREN); c1 = cond(pcpus, cgstat)
                ours = (ru1.ru_utime - ru0.ru_utime) + (ru1.ru_stime - ru0.ru_stime) + (c1["srv_us"] - c0["srv_us"]) / 1e6
                foreign = max(0.0, (c1["busy"] - c0["busy"]) - ours) / wall
                dirty = []
                dthr = c1["thr"][0][1] - c0["thr"][0][1]   # the package counter (the same on every cpu)
                core_thr = sum(b[0] - a[0] for a, b in zip(c0["thr"], c1["thr"]))
                if dthr > THROTTLE_RUN or (core_thr > 0 and os.environ.get("THROTTLE_CORE") == "1"): dirty.append("throttle(pkg+%d,core+%d)" % (dthr, core_thr))
                if foreign > QUIET_CORES: dirty.append("foreign=%.2f" % foreign)
                if c1["mem"] - c0["mem"] > 0.01 * wall * 1e6: dirty.append("memstall")
                if c1["swp"] - c0["swp"] > SWAPIN_PAGES: dirty.append("swapin+%d" % (c1["swp"] - c0["swp"]))
                if c1["prof"] != "balanced" or c0["prof"] != "balanced": dirty.append("profile=" + c1["prof"])
                if c1["boot"] - c0["boot"] > 0.5: dirty.append("slept")
                if "GAVE UP" in note: dirty.append("not-quiet")
                res = None
                for ln in p.stdout.splitlines():
                    if ln.startswith("RESULT "):
                        res = json.loads(ln[7:])
                status = "ok" if (res is not None and p.returncode == 0) else "fail"
                rec = dict(route=route, rep=rep, attempt=attempt, status=status, dirty=dirty, waited_s=round(waited, 1), wait_note=note, wall_s=round(wall, 1),
                           foreign_cores=round(foreign, 3), cond0=c0, cond1=c1, result=res, rc=p.returncode, stderr=p.stderr[-1500:] if status != "ok" else "")
                runs.write(json.dumps(rec) + "\n"); runs.flush()
                print("rep %d %-14s attempt %d %s dirty=%s wall=%.0fs temp=%s avail=%dMB waited=%.0fs" % (rep, route, attempt, status, dirty, wall, c1["temp"], c1["avail_mb"], waited), flush=True)
                if status == "ok" and not dirty:
                    break


if __name__ == "__main__":
    main()
