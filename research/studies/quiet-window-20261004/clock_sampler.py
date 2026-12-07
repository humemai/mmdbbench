"""clock_sampler.py DEADLINE_EPOCH OUT.jsonl: every 2 s, the cpuinfo_avg_freq (kHz) of cpus 0-3, x86_pkg_temp
(millidegrees), the suspend offset (CLOCK_BOOTTIME - CLOCK_MONOTONIC, s), and MemAvailable (kB). Added for the
refresh re-run pass (2026-10-04 quiet window): side_sampler.py records scaling_cur_freq, not cpuinfo_avg_freq, and
no suspend offset. Runs on cores 12-15; exits at the deadline."""
import glob
import json
import sys
import time

deadline = float(sys.argv[1])
out = open(sys.argv[2], "a", buffering=1)
pkg = next((z for z in sorted(glob.glob("/sys/class/thermal/thermal_zone*"))
            if open(f"{z}/type").read().strip() == "x86_pkg_temp"), None)
while time.time() < deadline:
    try:
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "avg_freq_khz_0_3": [int(open(f"/sys/devices/system/cpu/cpu{c}/cpufreq/cpuinfo_avg_freq").read())
                                    for c in range(4)],
               "pkg_temp_mC": int(open(f"{pkg}/temp").read()) if pkg else None,
               "sleep_off_s": round(time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic(), 3),
               "mem_available_kb": int([l for l in open("/proc/meminfo") if l.startswith("MemAvailable")][0].split()[1])}
        out.write(json.dumps(rec) + "\n")
    except Exception as e:  # keep sampling
        out.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "error": str(e)}) + "\n")
    time.sleep(2)
