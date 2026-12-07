#!/usr/bin/env python3
"""The sampler of the lane layout study (PREREG.md): host readings every few seconds while one run is measured, the perf counters of the run, and their summary per lane.

Everything is read from /proc and /sys (the same files as the Humem Ops sampler and lane-usage recording) plus one `perf stat` process per run. Nothing is changed on the
host. A file that cannot be read is a missing reading (None), never a made-up value. The sampler runs on the study's own sampling cores. Standard library only.
"""

import glob
import json
import os
import signal
import subprocess
import threading
import time
from pathlib import Path

HZ = os.sysconf("SC_CLK_TCK")
PERF_EVENTS = (
    "cycles",
    "instructions",
    "cache-references",
    "cache-misses",
    "context-switches",
    "cpu-migrations",
    "page-faults",
    "uncore_imc_free_running/data_read/",
    "uncore_imc_free_running/data_write/",
    "power/energy-pkg/",
)


def read(path):
    try:
        with open(path) as handle:
            return handle.read()
    except OSError:
        return None


def read_int(path):
    text = read(path)
    try:
        return int(text.strip()) if text is not None else None
    except ValueError:
        return None


def temp_files():
    """[(label, path)] of the coretemp chip: the package and every core sensor."""
    out = []
    for chip in glob.glob("/sys/class/hwmon/hwmon*"):
        if (read(chip + "/name") or "").strip() != "coretemp":
            continue
        for label in sorted(glob.glob(chip + "/temp*_label")):
            out.append(((read(label) or "").strip(), label.replace("_label", "_input")))
    return out


def package_temp():
    for label, path in temp_files():
        if label.startswith("Package"):
            value = read_int(path)
            return value / 1000 if value is not None else None
    return None


def cpu_times():
    """{cpu: (busy ticks, iowait ticks)} and the host's context switches and runnable count from /proc/stat."""
    cpus, extra = {}, {}
    for line in (read("/proc/stat") or "").splitlines():
        parts = line.split()
        if parts and parts[0].startswith("cpu") and parts[0] != "cpu":
            v = [int(x) for x in parts[1:9]]
            cpus[int(parts[0][3:])] = (v[0] + v[1] + v[2] + v[5] + v[6] + v[7], v[4])  # user nice system irq softirq steal; iowait apart
        elif parts and parts[0] in ("ctxt", "procs_running", "procs_blocked"):
            extra[parts[0]] = int(parts[1])
    return cpus, extra


def process_ticks(pid):
    text = read(f"/proc/{pid}/stat")
    if not text:
        return None
    rest = text[text.rindex(")") + 2:].split()
    return int(rest[11]) + int(rest[12])  # utime + stime


def keyed(path, keys):
    out = {}
    for line in (read(path) or "").splitlines():
        parts = line.replace(":", " ").split()
        if parts and parts[0] in keys:
            out[parts[0]] = int(parts[1])
    return out


def pressure():
    """{resource: total stall microseconds of the `some` line} from /proc/pressure."""
    out = {}
    for name in ("cpu", "memory", "io"):
        for line in (read(f"/proc/pressure/{name}") or "").splitlines():
            if line.startswith("some "):
                out[name] = int(line.rsplit("total=", 1)[1])
    return out


def disks():
    """(bytes read, bytes written, milliseconds busy) summed over the physical disks."""
    read_b = written = busy = 0
    for line in (read("/proc/diskstats") or "").splitlines():
        p = line.split()
        if len(p) > 12 and os.path.isdir(f"/sys/block/{p[2]}/device"):
            read_b, written, busy = read_b + int(p[5]) * 512, written + int(p[9]) * 512, busy + int(p[12])
    return read_b, written, busy


class Sampler:
    """The series of one run. `lanes` is {lane name: (cpu list, [probe pids])}; `watched` are the cores that must be idle when no lane of the run has them. Clocks and throttle
    counters are read for the watched cores and for every lane's cores."""

    def __init__(self, lanes, watched, interval, series_path):
        self.lanes, self.watched, self.interval, self.path = lanes, sorted(watched), interval, series_path
        self.reading = sorted(set(watched).union(*[set(cpus) for cpus, _ in lanes.values()]))
        self.rows = []
        self.temps = temp_files()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def snapshot(self):
        cpus, extra = cpu_times()
        row = {"t": time.time(), "cpu": {c: cpus[c] for c in cpus}, **extra}
        row["temp"] = {label: (read_int(path) or 0) / 1000 for label, path in self.temps}
        row["freq"] = {c: read_int(f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_cur_freq") for c in self.reading}
        row["throttle"] = {
            c: {
                key: read_int(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/{key}")
                for key in ("core_throttle_total_time_ms", "package_throttle_total_time_ms", "core_throttle_count", "package_throttle_count")
            }
            for c in self.reading
        }
        row["psi"] = pressure()
        row["mem"] = keyed("/proc/meminfo", ("MemAvailable", "SwapFree", "SwapTotal"))
        row["vm"] = keyed("/proc/vmstat", ("pgfault", "pgmajfault", "pswpin", "pswpout"))
        row["disk"] = disks()
        row["ticks"] = {name: [process_ticks(p) for p in pids] for name, (_, pids) in self.lanes.items()}
        return row

    def _loop(self):
        while not self._stop.wait(self.interval):
            self.rows.append(self.snapshot())

    def start(self):
        self.rows = [self.snapshot()]
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=30)

    def mark_end(self):
        """The last reading, taken while the probe processes still exist (their CPU time is gone once they are waited for)."""
        self.rows.append(self.snapshot())

    def write(self):
        with open(self.path, "w") as handle:
            for row in self.rows:
                handle.write(json.dumps(row, separators=(",", ":")) + "\n")

    def summary(self):
        first, last = self.rows[0], self.rows[-1]
        wall = max(1e-6, last["t"] - first["t"])
        out = {"wall_s": wall, "samples": len(self.rows)}
        pkg = [v for row in self.rows for k, v in row["temp"].items() if k.startswith("Package")]
        core = [v for row in self.rows for k, v in row["temp"].items() if k.startswith("Core")]
        out["pkg_c_max"] = max(pkg) if pkg else None
        out["pkg_c_mean"] = sum(pkg) / len(pkg) if pkg else None
        out["core_c_max"] = max(core) if core else None
        out["core_temp_max"] = {k: max(row["temp"][k] for row in self.rows) for k in first["temp"]}
        delta = lambda a, b: None if a is None or b is None else b - a  # noqa: E731
        out["psi_share"] = {k: (last["psi"][k] - first["psi"][k]) / 1e6 / wall for k in first["psi"] if k in last["psi"]}
        out["mem_available_min_gb"] = min(row["mem"].get("MemAvailable", 0) for row in self.rows) / 1048576
        out["swap_used_mb_max"] = max(row["mem"].get("SwapTotal", 0) - row["mem"].get("SwapFree", 0) for row in self.rows) / 1024
        out["vm_per_s"] = {k: (last["vm"][k] - first["vm"][k]) / wall for k in first["vm"] if k in last["vm"]}
        out["disk_read_mb_s"] = (last["disk"][0] - first["disk"][0]) / 1e6 / wall
        out["disk_write_mb_s"] = (last["disk"][1] - first["disk"][1]) / 1e6 / wall
        out["disk_busy_share"] = (last["disk"][2] - first["disk"][2]) / 1000 / wall
        out["ctxt_per_s"] = delta(first.get("ctxt"), last.get("ctxt")) / wall if "ctxt" in last else None
        out["procs_running_mean"] = sum(row.get("procs_running", 0) for row in self.rows) / len(self.rows)
        busy = {c: (last["cpu"][c][0] - first["cpu"][c][0]) / HZ / wall for c in last["cpu"]}
        out["cpu_busy"] = busy
        out["iowait_share_watched"] = sum(last["cpu"][c][1] - first["cpu"][c][1] for c in self.watched) / HZ / wall / max(1, len(self.watched))
        lanes, used = {}, set()
        for name, (cpus, pids) in self.lanes.items():
            used.update(cpus)
            # the CPU time of the lane's own probes between the first reading and the last one that still saw them; probes are pinned to the lane's cores
            own = 0.0
            for i in range(len(pids)):
                seen = [row["ticks"][name][i] for row in self.rows if row["ticks"][name][i] is not None]
                own += (seen[-1] - seen[0]) / HZ if seen else 0.0
            total = sum(busy[c] for c in cpus)
            throttle = {}
            for key, short in (("core_throttle_total_time_ms", "core_ms"), ("package_throttle_total_time_ms", "package_ms"), ("core_throttle_count", "core_count"), ("package_throttle_count", "package_count")):
                values = [delta(first["throttle"][c][key], last["throttle"][c][key]) for c in cpus if c in first["throttle"]]
                throttle[short] = None if not values or any(v is None for v in values) else max(values)
            freq = [row["freq"][c] for row in self.rows[1:] for c in cpus if row["freq"].get(c)]
            lanes[name] = {
                "foreign_cores": max(0.0, total - own / wall),
                "busy_cores": total,
                "own_cores": own / wall,
                "freq_mhz_mean": sum(freq) / len(freq) / 1000 if freq else None,
                "freq_mhz_min": min(freq) / 1000 if freq else None,
                **throttle,
            }
        out["lanes"] = lanes
        out["unused_watched_busy_cores"] = sum(busy[c] for c in self.watched if c not in used)
        return out


class Perf:
    """One `perf stat -a -A` over the measured window. `reason` says why there are no counters, when there are none."""

    def __init__(self, enabled, path, cpus):
        self.path, self.proc, self.reason = path, None, None if enabled else "counters off"
        self.cpus = cpus

    def start(self):
        if self.reason:
            return
        try:
            self.proc = subprocess.Popen(
                ["perf", "stat", "-a", "-A", "-x", ";", "-o", str(self.path), "-e", ",".join(PERF_EVENTS)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,  # no preexec_fn: the sampler thread runs here, and perf inherits the sampling cores from the study
            )
        except OSError as exc:
            self.reason = f"perf did not start: {exc}"

    def stop(self):
        if self.proc is None:
            return None
        self.proc.send_signal(signal.SIGINT)
        try:
            self.proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
            return None
        return parse_perf(read(self.path) or "")


def parse_perf(text):
    """{event: {cpu: value}} of a `perf stat -x ; -A` report. The two core PMUs of a hybrid CPU and the memory controllers are added together; a value perf did not count is left out."""
    out = {}
    for line in text.splitlines():
        parts = line.split(";")
        if len(parts) < 4 or not parts[0].startswith("CPU"):
            continue
        try:
            value = float(parts[1])
        except ValueError:
            continue
        event = parts[3]
        for prefix in ("cpu_core/", "cpu_atom/"):
            if event.startswith(prefix):
                event = event[len(prefix):]
        event = event.rstrip("/")
        for short in ("data_read", "data_write", "energy-pkg"):
            if short in event:
                event = short
        per_cpu = out.setdefault(event, {})
        cpu = int(parts[0][3:])
        per_cpu[cpu] = per_cpu.get(cpu, 0.0) + value
    return out


def perf_summary(counts, lanes, wall):
    """Per lane: instructions per cycle, L3 references (L2 misses) and L3 misses per thousand instructions, context switches and migrations per second; for the host: memory GB/s and package watts."""
    if not counts:
        return None
    out = {"lanes": {}}
    for name, (cpus, _) in lanes.items():
        total = {event: sum(per.get(c, 0.0) for c in cpus) for event, per in counts.items()}
        instr, cycles = total.get("instructions", 0.0), total.get("cycles", 0.0)
        out["lanes"][name] = {
            "ipc": instr / cycles if cycles else None,
            "llc_ref_per_kinstr": 1000 * total.get("cache-references", 0.0) / instr if instr else None,
            "llc_miss_per_kinstr": 1000 * total.get("cache-misses", 0.0) / instr if instr else None,
            "ctx_switches_per_s": total.get("context-switches", 0.0) / wall,
            "migrations_per_s": total.get("cpu-migrations", 0.0) / wall,
            "page_faults_per_s": total.get("page-faults", 0.0) / wall,
        }
    mib = sum(counts.get("data_read", {}).values()) + sum(counts.get("data_write", {}).values())
    out["mem_gb_s"] = mib * 1.048576 / 1000 / wall if "data_read" in counts else None
    energy = counts.get("energy-pkg")
    out["pkg_w"] = energy[min(energy)] / wall if energy else None  # one package: every listed cpu reads the same counter
    return out


def perf_usable(cpus):
    """(usable, perf_event_paranoid, reason). Counters are used only below 2; a short system-wide open on the sampling cores proves it works."""
    paranoid = read_int("/proc/sys/kernel/perf_event_paranoid")
    if paranoid is None or paranoid >= 2:
        return False, paranoid, f"perf_event_paranoid is {paranoid}: running without counters"
    try:
        done = subprocess.run(
            ["perf", "stat", "-a", "-A", "-x", ";", "-e", ",".join(PERF_EVENTS), "--", "true"],
            capture_output=True, text=True, timeout=30, preexec_fn=lambda: os.sched_setaffinity(0, cpus),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, paranoid, f"perf cannot be run ({exc}): running without counters"
    if done.returncode != 0 or not parse_perf(done.stderr):
        return False, paranoid, f"perf stat failed (exit {done.returncode}): running without counters"
    return True, paranoid, "counters on"


def cpu_dma_limit():
    """The effective CPU latency limit in microseconds (reading it sets nothing), or None."""
    try:
        with open("/dev/cpu_dma_latency", "rb", buffering=0) as handle:
            return int.from_bytes(handle.read(4), "little", signed=True)
    except OSError:
        return None


def sysfile(path):
    return (read(path) or "unknown").strip()


__all__ = ["Sampler", "Perf", "perf_summary", "perf_usable", "package_temp", "parse_perf", "cpu_times", "cpu_dma_limit", "sysfile", "read", "Path", "HZ"]
