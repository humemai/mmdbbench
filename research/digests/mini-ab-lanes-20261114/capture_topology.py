#!/usr/bin/env python3
"""capture_topology.py: capture the topology facts a host profile is validated against, READ-ONLY, so that the validator is tested on the REAL laptop and mini layouts.

  capture_topology.py dump                    print one JSON object {relative path: file text} of the files below, from the host it runs on (reads /sys and /proc, writes nothing)
  capture_topology.py materialize JSON DIR    write that JSON back as a fake root DIR/sys/... and DIR/proc/... (what LANE_SYSROOT and LANE_PROC_ROOT point at in the tests)
  capture_topology.py --selftest

On the mini it runs through ssh without writing anything there:  ssh mini 'python3 -I - dump' < capture_topology.py   (no __file__ is used, so stdin works)
Captured per cpu: topology/{thread_siblings_list, core_id, package_id}, cache/index*/{level, type, size, shared_cpu_list}, cpufreq/{scaling_governor, energy_performance_preference,
cpuinfo_max_freq, scaling_cur_freq}, thermal_throttle/core_throttle_total_time_ms; devices/cpu_*/cpus; intel_pstate/no_turbo; smt/active; hwmon names and package temperature;
the first `model name` of /proc/cpuinfo and the MemTotal line of /proc/meminfo. REMOVE WHEN: host profiles are retired."""
import glob
import json
import os
import re
import sys

CPU_FILES = ["topology/thread_siblings_list", "topology/core_id", "topology/package_id", "cpufreq/scaling_governor", "cpufreq/energy_performance_preference", "cpufreq/cpuinfo_max_freq",
             "cpufreq/scaling_cur_freq", "thermal_throttle/core_throttle_total_time_ms", "online"]
CACHE_FILES = ["level", "type", "size", "shared_cpu_list"]


def rd(path):
    try:
        with open(path) as fh:
            return fh.read()
    except OSError:
        return None


def dump(root="/"):
    out = {}

    def put(rel):
        v = rd(os.path.join(root, rel))
        if v is not None:
            out[rel] = v
    base = "sys/devices/system/cpu"
    cpus = sorted(int(m.group(1)) for m in (re.fullmatch(r"cpu(\d+)", d) for d in os.listdir(os.path.join(root, base))) if m)
    for c in cpus:
        for f in CPU_FILES:
            put(f"{base}/cpu{c}/{f}")
        for idx in sorted(glob.glob(os.path.join(root, f"{base}/cpu{c}/cache/index*"))):
            for f in CACHE_FILES:
                put(f"{base}/cpu{c}/cache/{os.path.basename(idx)}/{f}")
    for f in ("intel_pstate/no_turbo", "smt/active", "online", "present", "cpufreq/boost"):
        put(f"{base}/{f}")
    for d in sorted(glob.glob(os.path.join(root, "sys/devices/cpu_*"))):
        put(f"sys/devices/{os.path.basename(d)}/cpus")
    for h in sorted(glob.glob(os.path.join(root, "sys/class/hwmon/hwmon*"))):
        put(f"sys/class/hwmon/{os.path.basename(h)}/name")
        if (rd(h + "/name") or "").strip() == "coretemp":
            put(f"sys/class/hwmon/{os.path.basename(h)}/temp1_input")
    ci = rd(os.path.join(root, "proc/cpuinfo")) or ""
    m = re.search(r"^model name\s*:.*$", ci, re.M)
    out["proc/cpuinfo"] = (m.group(0) if m else "model name\t: unknown") + "\n"
    mi = rd(os.path.join(root, "proc/meminfo")) or ""
    m = re.search(r"^MemTotal:.*$", mi, re.M)
    out["proc/meminfo"] = (m.group(0) if m else "MemTotal: 0 kB") + "\n"
    return out


def materialize(data, dest):
    for rel, text in data.items():
        p = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as fh:
            fh.write(text)
    return dest


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "src")
        fake = {"sys/devices/system/cpu/cpu0/topology/thread_siblings_list": "0-1\n", "sys/devices/system/cpu/cpu1/topology/thread_siblings_list": "0-1\n",
                "sys/devices/system/cpu/cpu0/cache/index2/shared_cpu_list": "0-1\n", "sys/devices/cpu_core/cpus": "0-1\n", "sys/class/hwmon/hwmon3/name": "coretemp\n",
                "sys/class/hwmon/hwmon3/temp1_input": "55000\n", "sys/class/hwmon/hwmon1/name": "acpitz\n", "sys/devices/system/cpu/intel_pstate/no_turbo": "1\n",
                "proc/cpuinfo": "processor\t: 0\nmodel name\t: Test CPU\nflags : x\n", "proc/meminfo": "MemTotal:       100 kB\nMemFree: 1 kB\n"}
        materialize(fake, src)
        d = dump(src)
        assert d["sys/devices/system/cpu/cpu0/topology/thread_siblings_list"] == "0-1\n" and d["sys/devices/cpu_core/cpus"] == "0-1\n"
        assert d["proc/cpuinfo"] == "model name\t: Test CPU\n" and d["proc/meminfo"] == "MemTotal:       100 kB\n"
        assert "sys/class/hwmon/hwmon3/temp1_input" in d and "sys/class/hwmon/hwmon1/temp1_input" not in d      # only the coretemp sensor's value is kept
        again = materialize(d, os.path.join(td, "out"))
        assert dump(again)["sys/devices/system/cpu/cpu1/topology/thread_siblings_list"] == "0-1\n"
    print("capture_topology selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    if argv[:1] == ["dump"]:
        json.dump(dump(), sys.stdout, indent=0, sort_keys=True)
        sys.stdout.write("\n")
        return 0
    if argv[:1] == ["materialize"] and len(argv) == 3:
        materialize(json.load(open(argv[1])), argv[2])
        print("written", argv[2])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
