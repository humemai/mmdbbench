# summarize.py OUTDIR > summary body. Run with python3 -I. Numbers come only from the run outputs in OUTDIR.
import re, sys, glob, os, collections, statistics
out = sys.argv[1]
rx = re.compile(r'^RESULT (\S+)\s+(.+?)\s+(ok|BAD)\s+q=(\d+) recall=([\d.]+) short=(\d+) dup=(\d+) dead=(\d+) filterFail=(\d+) distOff=(\d+) unsorted=(\d+) overMax=(\d+) extra=(\d+) unknown=(\d+) threw=(\d+) top1miss=(\d+)(.*)$')
recall = collections.defaultdict(lambda: collections.defaultdict(list))   # (config, sim) -> label -> [recall]
for f in sorted(glob.glob(os.path.join(out, '*.txt'))):
    name = os.path.basename(f)[:-4]
    if not re.match(r'^(m25|m21|r25|r21)-', name): continue
    cfg = name.split('-')[0]; sim = name.split('-')[1]
    lines = open(f, errors='replace').read().splitlines()
    eng = next((l for l in lines if l.startswith('RESULT engine')), 'RESULT engine ?')
    exitl = lines[-1] if lines else 'no output'
    bad = collections.OrderedDict(); edge_bad = []; stab = []; reuse = 0; threw = collections.Counter()
    for l in lines:
        m = rx.match(l)
        if m:
            phase, label, st, q, rec = m.group(1), m.group(2), m.group(3), m.group(4), float(m.group(5))
            recall[(cfg, sim)][label].append(rec)
            if st == 'BAD':
                bad.setdefault(label, []).append(phase)
            if int(m.group(15)) > 0: threw[label] += 1
        elif l.startswith('EDGE BAD'): edge_bad.append(l[:230])
        elif ' stability ' in l and not re.search(r'lists 0/\d+, differing sets 0/', l): stab.append(l[7:200])
        elif 'deletedRidsReusedByLiveRecords=' in l:
            reuse = max(reuse, int(l.rsplit('=', 1)[1]))
    print('== %s | %s | last line: %s' % (name, eng[14:200], exitl))
    print('   structural BAD check labels (phases): ' + ('none' if not bad else '; '.join('%s [%d phases]' % (k, len(v)) for k, v in bad.items())))
    print('   EDGE BAD: ' + ('none' if not edge_bad else ' || '.join(edge_bad)))
    print('   stability lines with a difference: ' + ('none' if not stab else ' || '.join(stab)))
    print('   max deleted RIDs reused by live records: %d' % reuse)
print()
print('== recall (set overlap at k, tie tolerant) over all phases, mean [min] per config and similarity')
for (cfg, sim), d in sorted(recall.items()):
    parts = []
    for lab in ('plain k=10', 'plain k=100', 'filter RID list cat=c k=10', 'query by id-string key k=10', 'rerank (SELECT cat=c) k=10 cos'):
        if lab in d: parts.append('%s %.3f [%.3f]' % (lab, statistics.mean(d[lab]), min(d[lab])))
    print('%s %-12s %s' % (cfg, sim, ' | '.join(parts)))
