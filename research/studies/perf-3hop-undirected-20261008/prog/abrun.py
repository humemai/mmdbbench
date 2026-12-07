#!/usr/bin/env python3
"""abrun.py OUT.jsonl ROUNDS A B  where A,B = LIB:JDK:GAV:VARIANT. One docker JVM per arm per round, A then B, cores 12-15."""
import json, subprocess, sys, time, os, glob
out, rounds, A, B = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
here = os.path.dirname(os.path.abspath(__file__))
def pkg():
    for z in glob.glob('/sys/class/thermal/thermal_zone*'):
        if open(z + '/type').read().strip() == 'x86_pkg_temp':
            return int(open(z + '/temp').read()) // 1000
def thr():
    return sum(int(open(f'/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_count').read()) for c in range(12, 16))
with open(out, 'a') as f:
    for r in range(rounds + 1):
        for arm, spec in (('A', A), ('B', B)):
            lib, jdk, gav, var = spec.split(':')
            t0 = time.time(); p0 = pkg(); h0 = thr()
            res = subprocess.run([here + '/run.sh', lib, jdk, gav, 'time', var], capture_output=True, text=True)
            t1 = time.time(); h1 = thr()
            v = [l for l in res.stdout.splitlines() if l.startswith('VALUE')]
            if not v: print('FAIL', arm, res.stdout[-300:], res.stderr[-300:], flush=True); continue
            f.write(json.dumps({"round": r, "arm": arm, "value": float(v[0].split()[1]), "pkg_c": p0, "throttle": h1 - h0, "t0": t0, "t1": t1}) + "\n"); f.flush()
