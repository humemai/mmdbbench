"""Quiet-window watcher: every 5 s, one line with UTC time, load average, MemAvailable, the running containers
(name and cpuset), and the CLOCK_BOOTTIME - CLOCK_MONOTONIC offset. Lets every timed run be checked afterwards for
a foreign container or a suspend inside its window. Runs on cores 12-15; exits at the deadline (argv[1], epoch s)."""
import subprocess
import sys
import time

deadline = float(sys.argv[1])
out = open(sys.argv[2], "a", buffering=1)
while time.time() < deadline:
    try:
        ps = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True, timeout=20).stdout.split()
        cs = []
        for n in ps:
            c = subprocess.run(["docker", "inspect", "--format", "{{.HostConfig.CpusetCpus}}", n], capture_output=True,
                               text=True, timeout=20).stdout.strip()
            cs.append(f"{n}@{c}")
        ma = [l for l in open("/proc/meminfo") if l.startswith("MemAvailable")][0].split()[1]
        off = time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()
        out.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} load={open('/proc/loadavg').read().split()[0]} "
                  f"memavail_mib={int(ma) // 1024} sleep_off={off:.3f} containers={','.join(cs) or '-'}\n")
    except Exception as e:  # keep watching
        out.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} error {e}\n")
    time.sleep(5)
