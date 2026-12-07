#!/usr/bin/env python3
"""Aggregates out/*/summary.json: cycles, clean cycles, flagged cycles per job, and totals per (workload, flush, kill, jdk)."""
import json, glob, os, collections
here = os.path.dirname(os.path.abspath(__file__))
rows = []
tot = collections.defaultdict(lambda: [0, 0, 0])
for f in sorted(glob.glob(here + '/out/*/summary.json')):
    lab = f.split('/')[-2]
    if lab.startswith(('s-', 't1', 't2')):
        continue
    d = json.load(open(f))
    a = d['args']
    n = len(d['cycles'])
    flagged = [c for c in d['cycles'] if c.get('bad')]
    rk = sum(1 for c in d['cycles'] if c.get('recoverkill_in_recovery'))
    inj = collections.Counter((c.get('inject') or {}).get('kind') + ('-skipped' if (c.get('inject') or {}).get('skipped') else '') for c in d['cycles'] if c.get('inject'))
    bk = sum(len([b for b in c.get('backups', []) if 'rc' in b]) for c in d['cycles'])
    rows.append((lab, a['workload'], a['flush'], a['kill'], a['jdk'], a['lib'], n, n - len(flagged), len(flagged), rk, dict(inj), bk))
    key = (a['workload'], a['flush'], a['kill'] + ('+inject' if a['inject'] != 'none' else '') + ('+backup' if a.get('backup') else '') + ('+recoverkill' if a['recoverkill'] else '') + ('+asyncflush=false' if a['asyncflush'] == 'false' else ''), a['jdk'], a['lib'])
    t = tot[key]
    t[0] += n; t[1] += n - len(flagged); t[2] += len(flagged)
print('job cycles clean flagged killed-in-recovery inject restored-backups')
for r in rows:
    print(r[0], r[6], r[7], r[8], r[9], r[10], r[11])
print()
print('totals per workload/flush/mode/jdk/lib: cycles clean flagged')
for k in sorted(tot):
    print(k, *tot[k])
