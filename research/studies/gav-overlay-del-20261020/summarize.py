# REMOVE WHEN: see GavOverlayDel.java. Allocation per query (MB, median over runs) per build, mode, phase and query, from out/*.txt.
import glob, re, statistics, collections
rows = collections.defaultdict(list); counts_ok = {}
for f in sorted(glob.glob('out/*.txt')):
    sha, mode = f[4:-4].split('-')
    last = {}
    for line in open(f, errors='replace'):
        m = re.search(r'RESULT phase (\S+) (q\d) median \S+ ms alloc (\S+) MB/query count (\d+)', line)
        if m: rows[(sha, mode, m[1], m[2])].append(float(m[3])); last[m[2]] = int(m[4])
        m = re.search(r'RESULT noview q1 count (\d+) q2 count (\d+)', line)
        if m: counts_ok.setdefault(sha, []).append(last.get('q1') == int(m[1]) and last.get('q2') == int(m[2]))
order = ['58e00054b1', '63c58767c2', 'd576456843']
phases = ['compacted', 'overlay-add', 'rebuilt', 'overlay-delv', 'rebuilt2', 'overlay-dele']
for q in ['q1', 'q2']:
    print(f'\n{q} ({"1-hop" if q == "q1" else "2-hop"} count), MB allocated per query, median of runs')
    print('| build | mode | runs | ' + ' | '.join(phases) + ' |'); print('|---' * (3 + len(phases)) + '|')
    for sha in order:
        for mode in ['SYNCHRONOUS', 'ASYNCHRONOUS']:
            v = [rows.get((sha, mode, p, q), []) for p in phases]
            if not v[0]: continue
            print(f'| {sha} | {mode} | {len(v[0])} | ' + ' | '.join(f'{statistics.median(x):.2f}' for x in v) + ' |')
print('\nno-view counts equal the last overlay phase:', {k: f'{sum(v)}/{len(v)}' for k, v in counts_ok.items()})
