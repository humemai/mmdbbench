#!/usr/bin/env python3
"""memgate.py A_CAP_GIB B_CAP_GIB: the HUNT-PLAN memory gate for a served cell, prints OK or WAIT with the numbers.
Copied from ../verify-9218-20261005/memgate.py; changed: rule A takes the largest single new container (the 6 GiB server), rule B the sum of the new caps (server 6 GiB + client 4 GiB), since the client starts seconds after the server.
A: MemAvailable - new cap >= 8 GiB.  B: MemAvailable - sum(cap - current) over running capped containers - new cap >= 4 GiB."""
import subprocess, sys
A_NEW = int(float(sys.argv[1]) * (1 << 30)); NEW = int(float(sys.argv[2]) * (1 << 30))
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
a = avail - A_NEW; b = avail - head - NEW
ok = a >= (8 << 30) and b >= (4 << 30)
print(f"{'OK' if ok else 'WAIT'} newA={A_NEW>>20}M newB={NEW>>20}M MemAvailable={avail>>20}M A(avail-new)={a>>20}M>=8192 B(avail-headroom-new)={b>>20}M>=4096 headroom={head>>20}M containers=[{' '.join(rows)}]")
sys.exit(0 if ok else 1)
