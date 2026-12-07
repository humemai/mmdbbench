#!/usr/bin/env python3
"""Stall anatomy from a JFR recording: gaps over 400 ms between consecutive samples/events of each pool-* (client)
thread, then, for the largest gap, what every thread did inside it (event counts per 100 ms, file writes by thread and
file, native samples by stack). Usage: jfr_gaps.py out/jfr/X.jfr"""
import json, os, re, subprocess, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

f = os.path.abspath(sys.argv[1])
EV = 'jdk.ExecutionSample,jdk.NativeMethodSample,jdk.FileWrite,jdk.FileForce,jdk.ThreadPark,jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.GCPhasePause'
ev = json.loads(subprocess.run(['docker', 'run', '--rm', '--cpuset-cpus', '0-3', '-m', '2g', '--memory-swap', '2g', '-v', f'{os.path.dirname(f)}:/j:ro',
                                'eclipse-temurin:25-jdk', 'jfr', 'print', '--json', '--stack-depth', '64', '--events', EV, '/j/' + os.path.basename(f)],
                               capture_output=True, text=True).stdout)['recording']['events']
ts = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00')[:26] + '+00:00').timestamp()
hm = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%H:%M:%S.%f')[:-3]
def dur(d):
    m = re.match(r'PT(?:(\d+)M)?([\d.]+)S', d or 'PT0S'); return (int(m[1] or 0) * 60 + float(m[2])) * 1000 if m else 0
def frames(v, n=6):
    return [re.split(r'[./]', x['method']['type']['name'])[-1] + '.' + x['method']['name'] + ':' + str(x.get('lineNumber'))
            for x in ((v.get('stackTrace') or {}).get('frames') or [])][:n]
rows = []
for e in ev:
    v = e['values']; th = ((v.get('sampledThread') or v.get('eventThread') or {}).get('javaName')) or ''
    rows.append((ts(v['startTime']), th, e['type'].replace('jdk.', ''), dur(v.get('duration')), v))
per = defaultdict(list)
for r in rows:
    if r[1].startswith('pool-'): per[r[1]].append(r)
gaps = []
for th, xs in per.items():
    xs.sort(key=lambda r: r[0])
    for a, b in zip(xs, xs[1:]):
        if b[0] - a[0] > 0.4: gaps.append((b[0] - a[0], th, a, b))
gaps.sort(key=lambda g: -g[0])
print(f'{len(gaps)} gaps over 400 ms between consecutive samples or events of one client thread:')
for g, th, a, b in gaps[:12]:
    print(f'  {g * 1000:7.0f} ms {th} from {hm(a[0])}; before: {a[2]} {" <- ".join(frames(a[4], 5))}; after: {b[2]} {" <- ".join(frames(b[4], 5))}')
if gaps:
    t0 = gaps[0][2][0]; t1 = t0 + gaps[0][0]
    ins = [r for r in rows if t0 < r[0] < t1]
    print(f'\nInside the largest gap ({hm(t0)} to {hm(t1)}): events by thread and type:')
    for (th, t), n in sorted(Counter((r[1], r[2]) for r in ins).items()): print(f'  {th:32s} {t:20s} {n}')
    fw = defaultdict(lambda: [0, 0.0, 0])
    for r in ins:
        if r[2] == 'FileWrite':
            k = fw[(r[1], re.sub(r'\d+', 'N', os.path.basename(str(r[4].get('path')))))]; k[0] += 1; k[1] += r[3]; k[2] += int(r[4].get('bytesWritten') or 0)
    print('  file writes (thread, file, count, ms, MB):')
    for (th, p), (n, d, b) in sorted(fw.items(), key=lambda x: -x[1][2]): print(f'    {th:32s} {p:42s} {n:5d} {d:8.1f} ms {b / 1e6:7.1f} MB')
    ns = Counter((r[1], ' <- '.join(frames(r[4], 5))) for r in ins if r[2] == 'NativeMethodSample')
    print('  native samples (count, thread, stack):')
    for (th, k), n in ns.most_common(8): print(f'    {n:4d} {th}: {k}')
    lw = [r for r in ins if r[2] in ('ThreadPark', 'JavaMonitorEnter', 'JavaMonitorWait', 'FileForce', 'GCPhasePause')]
    print('  park, monitor, force, and GC events starting inside the gap (thread, type, ms, stack):')
    for r in sorted(lw, key=lambda r: -r[3])[:10]: print(f'    {r[1]:32s} {r[2]:18s} {r[3]:8.1f} {" <- ".join(frames(r[4], 5))}')
