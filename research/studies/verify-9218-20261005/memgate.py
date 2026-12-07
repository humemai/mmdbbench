#!/usr/bin/env python3
"""memgate.py [CAP_GIB=4]: the HUNT-PLAN memory gate for one new container of CAP_GIB, prints OK or WAIT with the numbers.
Copied from ../concurrency-20261004/memgate.py; changed: the new container's cap is an argument (part B runs a 6 GiB server).
A: MemAvailable - new cap >= 8 GiB.  B: MemAvailable - sum(cap - current) over running capped containers - new cap >= 4 GiB."""
import subprocess, sys
NEW = int(float(sys.argv[1]) * (1 << 30)) if len(sys.argv) > 1 else 4 << 30
mem = {l.split(':')[0]: int(l.split()[1]) * 1024 for l in open('/proc/meminfo')}
avail = mem['MemAvailable']
ids = subprocess.run(['docker', 'ps', '-q', '--no-trunc'], capture_output=True, text=True).stdout.split()
head = 0; rows = []
for cid in ids:
    cap = int(subprocess.run(['docker', 'inspect', '-f', '{{.HostConfig.Memory}}', cid], capture_output=True, text=True).stdout.strip() or 0)
    try:
        cur = int(open(f'/sys/fs/cgroup/system.slice/docker-{cid}.scope/memory.current').read())
    except OSError:
        cur = 0
    if cap > 0:
        head += max(0, cap - cur)
    rows.append(f'{cid[:12]}:cap={cap>>20}M,cur={cur>>20}M')
a = avail - NEW; b = avail - head - NEW
ok = a >= (8 << 30) and b >= (4 << 30)
print(f"{'OK' if ok else 'WAIT'} new={NEW>>20}M MemAvailable={avail>>20}M A(avail-new)={a>>20}M>=8192 B(avail-headroom-new)={b>>20}M>=4096 headroom={head>>20}M containers=[{' '.join(rows)}]")
sys.exit(0 if ok else 1)
