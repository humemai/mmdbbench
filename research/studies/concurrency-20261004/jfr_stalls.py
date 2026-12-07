#!/usr/bin/env python3
"""Long waits in a JFR recording: every park, monitor, sleep, file, and GC event of at least MIN_MS, with its stack.
Usage: jfr_stalls.py out/jfr/X.jfr [min_ms]   (runs `jfr print --json` in eclipse-temurin:25-jdk on cores 0-3)"""
import json, os, re, subprocess, sys

f = os.path.abspath(sys.argv[1]); min_ms = float(sys.argv[2]) if len(sys.argv) > 2 else 300
EV = 'jdk.ThreadPark,jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadSleep,jdk.FileForce,jdk.FileWrite,jdk.FileRead,jdk.GarbageCollection,jdk.SafepointBegin'
out = subprocess.run(['docker', 'run', '--rm', '--cpuset-cpus', '0-3', '-m', '2g', '--memory-swap', '2g', '-v', f'{os.path.dirname(f)}:/j:ro',
                      'eclipse-temurin:25-jdk', 'jfr', 'print', '--json', '--stack-depth', '64', '--events', EV, '/j/' + os.path.basename(f)],
                     capture_output=True, text=True).stdout
events = json.loads(out)['recording']['events']


def dur_ms(d):
    m = re.match(r'PT(?:(\d+)M)?([\d.]+)S', d or 'PT0S')
    return (int(m[1] or 0) * 60 + float(m[2])) * 1000 if m else 0


rows = []
for e in events:
    v = e['values']
    d = dur_ms(v.get('duration'))
    if d < min_ms:
        continue
    th = (v.get('eventThread') or {}).get('javaName', '?')
    frames = [re.split(r'[./]', fr['method']['type']['name'])[-1] + '.' + fr['method']['name'] + ':' + str(fr.get('lineNumber'))
              for fr in ((v.get('stackTrace') or {}).get('frames') or [])]
    extra = ''
    if e['type'] in ('jdk.FileForce', 'jdk.FileWrite', 'jdk.FileRead'):
        extra = ' path=' + str(v.get('path')) + ' bytes=' + str(v.get('bytesWritten', v.get('bytesRead', '')))
    if e['type'] == 'jdk.ThreadPark':
        extra = ' parkedClass=' + str((v.get('parkedClass') or {}).get('name')) + ' timeout=' + str(v.get('timeout'))
    if e['type'] in ('jdk.JavaMonitorEnter', 'jdk.JavaMonitorWait'):
        extra = ' monitorClass=' + str((v.get('monitorClass') or {}).get('name'))
    rows.append((v.get('startTime'), d, e['type'], th, extra, frames))
rows.sort()
print(f'{len(rows)} events of at least {min_ms:.0f} ms in {os.path.basename(f)} (of {len(events)} events of the listed types)')
for st, d, t, th, extra, frames in rows:
    print(f'{st} {d:8.1f} ms {t} thread={th}{extra}')
    eng = [x for x in frames if not x.startswith(('Unsafe.', 'LockSupport.', 'Thread.', 'Object.'))][:14]
    print('    ' + ' <- '.join(eng))
