#!/usr/bin/env python3
"""Where the client threads wait: ThreadPark, JavaMonitorEnter, and JavaMonitorWait events (>= the recording's threshold)
of the pool-* threads (the measured client threads), summed by the first four com.arcadedb frames of the stack, plus the
CPU samples of those threads by top engine frame. Usage: jfr_contention.py out/jfr/X.jfr [top]"""
import json, os, re, subprocess, sys
from collections import Counter, defaultdict

f = os.path.abspath(sys.argv[1]); top = int(sys.argv[2]) if len(sys.argv) > 2 else 15
EV = 'jdk.ThreadPark,jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ExecutionSample'
out = subprocess.run(['docker', 'run', '--rm', '--cpuset-cpus', '0-3', '-m', '3g', '--memory-swap', '3g', '-v', f'{os.path.dirname(f)}:/j:ro',
                      'eclipse-temurin:25-jdk', 'jfr', 'print', '--json', '--stack-depth', '64', '--events', EV, '/j/' + os.path.basename(f)],
                     capture_output=True, text=True).stdout
events = json.loads(out)['recording']['events']


def dur_ms(d):
    m = re.match(r'PT(?:(\d+)M)?([\d.]+)S', d or 'PT0S')
    return (int(m[1] or 0) * 60 + float(m[2])) * 1000 if m else 0


def frames(v):
    fr = ((v.get('stackTrace') or {}).get('frames') or [])
    return [re.split(r'[./]', x['method']['type']['name'])[-1] + '.' + x['method']['name'] + ':' + str(x.get('lineNumber'))
            for x in fr if 'arcadedb' in x['method']['type']['name']]


wait = defaultdict(lambda: [0, 0.0]); cpu = Counter(); nthreads = set(); total = defaultdict(float)
pool = defaultdict(lambda: {'threads': set(), 'wait': 0.0, 'cpu': 0, 'keys': Counter()})
for e in events:
    v = e['values']
    th = (v.get('eventThread') or v.get('sampledThread') or {}).get('javaName', '')
    if not th.startswith('pool-'):
        continue
    nthreads.add(th)
    pn = int(th.split('-')[1]); P = pool[pn]; P['threads'].add(th)
    key = ' <- '.join(frames(v)[:4]) or '(no engine frame)'
    if e['type'] == 'jdk.ExecutionSample':
        cpu[key.split(' <- ')[0]] += 1; P['cpu'] += 1
    else:
        d = dur_ms(v.get('duration'))
        w = wait[(e['type'].replace('jdk.', ''), key)]
        w[0] += 1; w[1] += d; total[e['type']] += d; P['wait'] += d; P['keys'][key.split(' <- ')[0]] += d
print(f'{os.path.basename(f)}: {len(nthreads)} pool threads; total wait ms by type: ' + ', '.join(f'{k} {v:.0f}' for k, v in total.items()))
print(f'Top {top} waits by total ms (count, total ms, type, first four engine frames):')
for (t, k), (n, d) in sorted(wait.items(), key=lambda x: -x[1][1])[:top]:
    print(f'  {n:6d} {d:10.1f} ms {t:16s} {k}')
s = sum(cpu.values())
print(f'CPU samples of pool threads: {s}; top {top} leaf engine frames:')
for k, n in cpu.most_common(top):
    print(f'  {n:6d} {100 * n / max(1, s):5.1f}% {k}')
print('Per executor (pool N, in creation order: one per measured cell), threads, CPU samples, wait ms, top wait frame:')
for pn in sorted(pool):
    P = pool[pn]
    kk = P['keys'].most_common(1)
    print(f"  pool-{pn}: {len(P['threads'])} threads, cpu {P['cpu']}, wait {P['wait']:.0f} ms" + (f", top {kk[0][0]} {kk[0][1]:.0f} ms" if kk else ''))
