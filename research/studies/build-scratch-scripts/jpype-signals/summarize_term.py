import json, glob, collections, statistics, sys, os
S = '$BUILD_SCRATCH/jpype-signals/results'

def outcome(r):
    if r.get('outcome'):
        return r['outcome']
    if r['rc'] is None:
        return 'alive after 10 s'
    rc = r['rc']
    tag = {0: 'exit 0', 143: 'exit 143', 130: 'exit 130', 1: 'exit 1', -15: 'killed by SIGTERM', -6: 'SIGABRT', -11: 'SIGSEGV', -2: 'killed by SIGINT'}.get(rc, 'rc %s' % rc)
    if r.get('hs_err'):
        tag += ' + hs_err'
    if rc == 1 and r.get('interrupted_exc'):
        tag += ' (InterruptedException)'
    if rc == 1 and r.get('keyboard_interrupt') and not r.get('interrupted_exc'):
        tag += ' (KeyboardInterrupt)'
    return tag

def cell(rows):
    c = collections.Counter(outcome(r) for r in rows)
    ts = [r['elapsed_s'] for r in rows if r.get('elapsed_s') is not None]
    parts = ['%dx %s' % (v, k) for k, v in c.most_common()]
    s = '; '.join(parts)
    if ts:
        s += ' [exit after %.2f s median, %.2f s max]' % (statistics.median(ts), max(ts))
    return s

def load(prefix, build, jdk):
    f = '%s/%s-%s-jdk%s.jsonl' % (S, prefix, build, jdk)
    if not os.path.exists(f):
        return []
    return [json.loads(l) for l in open(f)]

if __name__ == '__main__':
    prefix = sys.argv[1]
    builds = sys.argv[2].split(',')
    for jdk in ('21', '25'):
        for b in builds:
            rows = load(prefix, b, jdk)
            if not rows:
                continue
            print('\n### %s JDK %s (%d trials)' % (b, jdk, len(rows)))
            cells = collections.OrderedDict()
            for r in rows:
                cells.setdefault((r['state'], r['block'], r['sig']), []).append(r)
            for (st, bl, sg), v in cells.items():
                print('- %s / %s / %s (n=%d): %s' % (sg, st, bl, len(v), cell(v)))
