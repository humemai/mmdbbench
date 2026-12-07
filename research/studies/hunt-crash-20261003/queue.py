#!/usr/bin/env python3
"""queue.py JOBFILE [WORKERS]: each line 'label args...' runs drive.py with --label label args. Appends progress to out/queue.log."""
import subprocess, sys, os, time, threading, shlex
here = os.path.dirname(os.path.abspath(__file__))
jobs = [l.strip() for l in open(sys.argv[1]) if l.strip() and not l.startswith('#')]
workers = int(sys.argv[2]) if len(sys.argv) > 2 else 2
lock = threading.Lock()
log = open(here + '/out/queue.log', 'a')
def run():
    while True:
        with lock:
            if not jobs: return
            j = jobs.pop(0)
        label, rest = j.split(' ', 1)
        os.makedirs(f'{here}/out/{label}', exist_ok=True)
        t0 = time.time()
        with open(f'{here}/out/{label}/drive.log', 'w') as f:
            r = subprocess.run(['python3', here + '/drive.py', '--label', label] + shlex.split(rest), stdout=f, stderr=subprocess.STDOUT)
        tail = open(f'{here}/out/{label}/drive.log').read().strip().splitlines()[-1:]
        with lock:
            log.write(f'{time.strftime("%H:%M:%S")} {label} rc={r.returncode} {round(time.time()-t0)}s {tail}\n'); log.flush()
ts = [threading.Thread(target=run) for _ in range(workers)]
[t.start() for t in ts]; [t.join() for t in ts]
log.write('QUEUE DONE\n'); log.flush()
