#!/usr/bin/env python3
"""REMOVE WHEN: the resource-profile standard (PROPOSAL.md) is adopted or dropped. Synthetic target for selftest.py (stands in for a study run; no study code).
synth_target.py SECONDS DBDIR CPU: pin to CPU, touch 1 GiB of anonymous memory, map and read a 256 MiB file, start one child (64 MiB, sleeps), hold 20 fds and 3 idle
threads, write ~20 MiB/s into DBDIR, and count loop iterations of a fixed busy loop for SECONDS. Prints `TARGET iters=N hwm_mib=X disk_mib=Y wrote_b=Z`."""
import mmap, os, subprocess, sys, threading, time

secs, db, cpu = float(sys.argv[1]), sys.argv[2], int(sys.argv[3])
MB = int(os.environ.get("SYNTH_MB", "1024")); FMB = int(os.environ.get("SYNTH_FILE_MB", "256")); IDLE = os.environ.get("SYNTH_IDLE") == "1"   # IDLE: plumbing check only, sleeps instead of spinning
os.sched_setaffinity(0, {cpu})
os.makedirs(db, exist_ok=True)
big = bytearray(MB << 20)
for i in range(0, len(big), 4096):
    big[i] = 1
mp = os.path.join(db, "mapped.bin")
with open(mp, "wb") as f:
    f.write(os.urandom(1 << 20) * FMB)
fh = open(mp, "rb")
mm = mmap.mmap(fh.fileno(), 0, prot=mmap.PROT_READ)
s = 0
for i in range(0, len(mm), 4096):
    s += mm[i]
child = subprocess.Popen([sys.executable, "-c", "import time; b = bytearray(64 << 20)\nfor i in range(0, len(b), 4096): b[i] = 1\ntime.sleep(%f)" % (secs + 5)])
keep = [open(os.devnull) for _ in range(20)]
for _ in range(3):
    threading.Thread(target=time.sleep, args=(secs + 5,), daemon=True).start()
log = open(os.path.join(db, "log.bin"), "wb")
blk = os.urandom(1 << 20)
wrote = 0
n = 0
t_end = time.perf_counter() + secs
next_w = time.perf_counter()
while True:
    now = time.perf_counter()
    if now >= t_end:
        break
    if now >= next_w:
        log.write(blk); log.flush(); wrote += len(blk); next_w += 0.05
    if IDLE:
        time.sleep(0.01)
    for _ in range(2000):
        n += 1
log.close()
hwm = int([l for l in open("/proc/self/status") if l.startswith("VmHWM")][0].split()[1]) / 1024.0
disk = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(db) for f in fs) / 1048576.0
child.kill(); child.wait()
print(f"TARGET iters={n} hwm_mib={hwm:.1f} disk_mib={disk:.1f} wrote_b={wrote + (FMB << 20)}", flush=True)
