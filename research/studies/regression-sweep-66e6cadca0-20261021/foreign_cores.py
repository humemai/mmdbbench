#!/usr/bin/env python3
"""foreign_cores.py CORES [PREFIX]: exit 0 when a running docker container whose name does not start with PREFIX (default sweep-af98) is pinned to a cpuset that overlaps CORES (e.g. 6-7), else exit 1.
Prints the container name. Used by ab_run.sh to pause while another AI session holds the timing cores."""
import subprocess, sys

def cpus(s):
    out = set()
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-"); out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out

want = cpus(sys.argv[1]); prefix = sys.argv[2] if len(sys.argv) > 2 else "sweep-af98"
names = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split()
for n in names:
    if n.startswith(prefix):
        continue
    cs = subprocess.run(["docker", "inspect", "--format", "{{.HostConfig.CpusetCpus}}", n], capture_output=True, text=True).stdout.strip()
    if cs == "" or cpus(cs) & want:   # no cpuset = may run anywhere
        print(n, cs or "(any)"); sys.exit(0)
sys.exit(1)
