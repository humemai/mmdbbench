#!/usr/bin/env python3
"""mini_watch.py (2026-11-14; REMOVE WHEN: the native-update-bisect study is finished).

Runs ON THE MINI beside mini_run.sh, pinned to the harness E cores, as the in-run supervisor of the lane kit's convention for ONE solo study.
Every 5 s: the kill-switch files, the dead-man deadline (until + 45 min), turbo (intel_pstate/no_turbo must stay 1), the MemAvailable floor (4 GiB).
Every 10 s: the lane kit's guard (lanes.py guard) minus the study's own solo lease; two refusals in a row stop the run.
Every 15 s: one line of the series OUT/mini/watch.tsv (time, no_turbo, package C, frequency of the two pinned threads, throttle ms, MemAvailable, guard reasons) and the new samples of the
mini's noise sampler (mini_noise.py) appended to OUT/mini/noise-slice.jsonl, which score.py reads (SCORE_NOISE).
It holds /dev/cpu_dma_latency at --dma-us (the cell's BENCH_CPU_DMA_LATENCY_US, default 10) for as long as it lives and records whether that worked.
A stop writes OUT/mini/STOPPED with the reason and kills every process of the run's session (TERM, 20 s, KILL); run_ab.sh then resumes later: finished runs are skipped, the unit round in flight is dropped.
Exit: 0 when the run's session leader is gone (finished), 3 after a stop.
"""
import argparse
import os
import signal
import struct
import subprocess
import sys
import time

SYS = "/sys/devices/system/cpu"


def rd(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def pkg_temp_c():
    try:
        names = sorted(os.listdir("/sys/class/hwmon"))
    except OSError:
        return None
    for h in names:
        base = "/sys/class/hwmon/" + h
        if rd(base + "/name") == "coretemp":
            v = rd(base + "/temp1_input")
            if v.isdigit():
                return int(v) / 1000.0
    return None


def mem_avail_mib():
    for line in rd("/proc/meminfo").splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return 0


def freq_khz(cpu):
    v = rd(f"{SYS}/cpu{cpu}/cpufreq/scaling_cur_freq")
    return int(v) if v.isdigit() else -1


def throttle_ms(cpus):
    return sum(int(x) for x in (rd(f"{SYS}/cpu{c}/thermal_throttle/core_throttle_total_time_ms") for c in cpus) if x.isdigit())


def session_pids(sid):
    out = []
    try:
        names = os.listdir("/proc")
    except OSError:
        return out
    for d in names:
        if not d.isdigit():
            continue
        st = rd(f"/proc/{d}/stat")
        if not st or ")" not in st:
            continue
        rest = st[st.rindex(")") + 2:].split()
        if len(rest) > 3 and rest[3] == str(sid) and rest[0] not in ("Z", "X"):
            out.append(int(d))
    return out


def kill_session(sid, grace=20.0):
    me = os.getpid()
    for sig, wait in ((signal.SIGTERM, grace), (signal.SIGKILL, 5.0)):
        pids = [p for p in session_pids(sid) if p != me]
        if not pids:
            return
        for p in pids:
            try:
                os.kill(p, sig)
            except OSError:
                pass
        t0 = time.time()
        while time.time() - t0 < wait and [p for p in session_pids(sid) if p != me]:
            time.sleep(0.5)


def guard_reasons(kit, job):
    try:
        r = subprocess.run([sys.executable, "-I", kit, "guard"], capture_output=True, text=True, timeout=60)   # sys.executable is the mini's python3 (the watcher is started with `python3 -I`), as the lane kit runs its guard
    except (OSError, subprocess.TimeoutExpired) as e:
        return [f"the guard could not run ({e}): fails closed"]
    own = f"lease held by job {job} (pid"
    why = [ln for ln in r.stdout.splitlines() if ln.startswith("REFUSED: ") and own not in ln]
    if not why and "guard: " not in r.stdout:
        why.append("the guard printed no verdict: fails closed")
    return why


def hold_dma(us):
    if us <= 0:
        return None, "off (MINI_DMA_US=0)"
    try:
        f = open("/dev/cpu_dma_latency", "wb", buffering=0)
        f.write(struct.pack("=i", us))
        return f, f"held at {us} us"
    except OSError as e:
        return None, f"NOT held ({e})"


class NoiseSlice:
    """Appends the complete new lines of the sampler's file to a small file for score.py (ab.py reads the whole noise file once per pair; the sampler's file is 100 MB)."""

    def __init__(self, src, dst):
        self.src, self.dst = src, dst
        try:
            size = os.path.getsize(src)
        except OSError:
            size = 0
        self.off = max(0, size - 2 * 1024 * 1024)
        self.first = self.off > 0
        open(dst, "ab").close()

    def step(self):
        try:
            size = os.path.getsize(self.src)
        except OSError:
            return
        if size <= self.off:
            return
        with open(self.src, "rb") as f:
            f.seek(self.off)
            data = f.read(size - self.off)
        if self.first:
            nl = data.find(b"\n")
            if nl < 0:
                return
            self.off += nl + 1
            data = data[nl + 1:]
            self.first = False
        end = data.rfind(b"\n")
        if end < 0:
            return
        with open(self.dst, "ab") as o:
            o.write(data[:end + 1])
        self.off += end + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sid", type=int, required=True)
    ap.add_argument("--until", type=float, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cpus", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--kit", required=True)
    ap.add_argument("--stop-files", default="")
    ap.add_argument("--noise-src", required=True)
    ap.add_argument("--noise-dst", required=True)
    ap.add_argument("--dma-us", type=int, default=10)
    a = ap.parse_args()
    cpus = [int(x) for x in a.cpus.split(",")]
    stops = [x for x in a.stop_files.split(",") if x]
    os.makedirs(a.out, exist_ok=True)
    dma, dma_note = hold_dma(a.dma_us)
    with open(os.path.join(a.out, "dma.txt"), "w") as f:
        f.write(f"cpu_dma_latency {dma_note}\n")
    tsv = os.path.join(a.out, "watch.tsv")
    new = not os.path.exists(tsv)
    series = open(tsv, "a", buffering=1)
    if new:
        series.write("iso\tno_turbo\tpkg_c\t" + "\t".join(f"khz_cpu{c}" for c in cpus) + "\tthrottle_ms\tmem_avail_mib\tguard_reasons\n")
    noise = NoiseSlice(a.noise_src, a.noise_dst)
    bad, n_guard, last_guard, last_series = 0, -1, 0.0, 0.0

    def stop(reason):
        with open(os.path.join(a.out, "STOPPED"), "a") as f:
            f.write(f"{time.strftime('%F %T')} {reason}\n")
        print(f"mini_watch: STOP: {reason}", flush=True)
        kill_session(a.sid)
        return 3

    while True:
        if not os.path.exists(f"/proc/{a.sid}"):
            print("mini_watch: the run's session leader is gone: finished", flush=True)
            return 0
        now = time.time()
        for f in stops:
            if os.path.exists(f):
                return stop(f"kill-switch file {f}")
        if now > a.until + 2700:
            return stop("dead-man deadline passed (until + 45 min)")
        if rd(SYS + "/intel_pstate/no_turbo") != "1":
            return stop("intel_pstate/no_turbo is not 1: turbo is on")
        if mem_avail_mib() < 4096:
            return stop(f"MemAvailable {mem_avail_mib()} MiB is below 4096 MiB")
        if now - last_guard >= 10:
            last_guard = now
            why = guard_reasons(a.kit, a.job)
            n_guard = len(why)
            bad = bad + 1 if why else 0
            if bad >= 2:
                return stop("the guard refuses twice in a row: " + " | ".join(why)[:300])
        if now - last_series >= 15:
            last_series = now
            t = pkg_temp_c()
            series.write("\t".join([time.strftime("%FT%T"), rd(SYS + "/intel_pstate/no_turbo"), "na" if t is None else f"{t:.0f}"]
                                   + [str(freq_khz(c)) for c in cpus] + [str(throttle_ms(cpus)), str(mem_avail_mib()), str(n_guard)]) + "\n")
            noise.step()
        time.sleep(5)


if __name__ == "__main__":
    sys.exit(main())
