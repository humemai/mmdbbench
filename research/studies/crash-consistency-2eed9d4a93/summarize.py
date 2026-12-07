# REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
# python3 -I summarize.py: table of workload x threads x flush x runs with class counts, from out/*.txt (tag = [PREFIX-]WL-tN-fFLUSH-rK-jJDK)
import re, glob, collections, os
rows = collections.defaultdict(collections.Counter); tx = collections.defaultdict(int); cand = []
for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out', '*.txt'))):
    b = os.path.basename(f)[:-4]
    m = re.match(r'(?:(ns|sn|ic|icd|icc|tsk|big|vch|f2)-)?(graphg|graph|doc|vec|ts)-t(\d+)-f(\w+?)-r(\d+)-j(\d+)$', b)
    if not m: continue
    t = open(f, errors='replace').read()
    r = re.search(r'^RESULT wl=\S+ threads=\S+ class=(\S+) cands=(\d+) losses=(\d+)(.*)$', t, re.M)
    c = r.group(1) if r else 'NO-RESULT'
    n = re.search(r'committed txs logged: (\d+)', t); n = int(n.group(1)) if n else 0
    key = (m.group(1) or 'base', m.group(2), int(m.group(3)), m.group(4), m.group(6))
    rows[key][c] += 1; tx[key] += n
    if c in ('CAND', 'NO-RESULT'): cand.append((b, r.group(4)[:260] if r else t[-200:]))
print('%-5s %-7s %3s %-8s %-4s %4s  %s' % ('set', 'wl', 'thr', 'flush', 'jdk', 'runs', 'classes (committed txs logged over all runs)'))
for k in sorted(rows):
    print('%-5s %-7s %3d %-8s %-4s %4d  %s  (%d txs)' % (k[0], k[1], k[2], k[3], k[4], sum(rows[k].values()), ', '.join('%s %d' % kv for kv in sorted(rows[k].items())), tx[k]))
print()
for b, d in cand: print('CAND', b, d)
