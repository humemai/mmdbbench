# REMOVE WHEN: see GavSchema.java. python3 -I summarize.py: per run counts, every non-clean accepted result, and the verdict differences between runs.
import glob, re, collections, os
here = os.path.dirname(os.path.abspath(__file__))
runs = {}
for f in sorted(glob.glob(here + '/out/*-2?-*.txt')):
    b = os.path.basename(f)[:-4]
    if b.startswith('log-') or '-t3' in b or re.search(r'-(p\d|ctl|proptype)$', b): continue
    rows = {}
    for l in open(f):
        if not l.startswith('RESULT ') or ' | ' not in l or l.startswith('RESULT   '): continue
        p = [x.strip() for x in l[7:].split(' | ')]
        if len(p) < 9: continue
        key = (p[0], p[1], p[2])
        rows[key] = dict(verdict=p[4].split(' (')[0], msg=p[4], live=p[5].split(' reopen=')[0], reopen='reopen=' + p[5].split(' reopen=')[1], view=p[6], flags=p[9].replace('flags=', ''), post=p[7], extra=' | '.join(p[10:]))
    runs[b] = rows
for b, rows in runs.items():
    c = collections.Counter((r['verdict'], r['flags'] == '-') for r in rows.values())
    print(f"== {b}: {len(rows)} results, accepted={sum(v for (a, _), v in c.items() if a == 'accepted')}, refused={sum(v for (a, _), v in c.items() if a == 'refused')}, accepted+flagged={c[('accepted', False)]}, harness-err={sum(1 for r in rows.values() if r['verdict'] == 'HARNESS-ERR')}")
    for k, r in rows.items():
        if r['verdict'] == 'accepted' and r['flags'] != '-' or r['verdict'] == 'HARNESS-ERR':
            print('  ', ' | '.join(k), '|', r['live'], r['reopen'], '|', r['view'], '|', r['flags'])
names = list(runs)
for i, a in enumerate(names):
    for b in names[i + 1:]:
        if a.split('-')[1:] != b.split('-')[1:] and a.split('-')[1:3] != b.split('-')[1:3]: pass
        if a.split('-')[1:] == b.split('-')[1:]:
            d = [(k, runs[a][k]['verdict'], runs[b][k]['verdict']) for k in runs[a] if k in runs[b] and runs[a][k]['verdict'] != runs[b][k]['verdict']]
            print(f"-- verdict differences {a} vs {b}: {len(d)}")
            for k, x, y in d: print('  ', ' | '.join(k), x, '->', y)
