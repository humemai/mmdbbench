import collections, statistics, sys
from summarize_term import load, outcome

SHORT = {
    'SIGABRT + hs_err': 'crash (SIGABRT, hs_err)',
    'alive after 10 s': 'still running at 10 s',
    'exit 143': 'exit 143',
    'exit 0': 'exit 0',
    'exit 130': 'exit 130',
    'exit 1 (InterruptedException)': 'exit 1 (InterruptedException)',
    'killed by SIGINT': 'KeyboardInterrupt, died by SIGINT',
}

def cell(rows):
    c = collections.Counter(outcome(r) for r in rows)
    n = len(rows)
    parts = []
    for k, v in c.most_common():
        parts.append('%d/%d %s' % (v, n, SHORT.get(k, k)))
    ts = [r['elapsed_s'] for r in rows if r.get('elapsed_s') is not None and r.get('rc') in (0, 143, 130)]
    s = '; '.join(parts)
    if ts:
        s += ' (%.2f s)' % statistics.median(ts)
    return s

def table(prefix, builds, labels, jdk, order, blocks=None):
    data = {b: load(prefix, b, jdk) for b in builds}
    cells = collections.OrderedDict()
    for b in builds:
        for r in data[b]:
            cells.setdefault((r['sig'], r['state'], r['block']), {}).setdefault(b, []).append(r)
    print('| signal / Python handler / main thread | ' + ' | '.join(labels) + ' |')
    print('|---|' + '---|' * len(builds))
    for key in sorted(cells, key=lambda k: order.index((k[1], k[2])) if (k[1], k[2]) in order else 99):
        if blocks and key[2] not in blocks:
            continue
        print('| %s / %s / %s | ' % key + ' | '.join(cell(cells[key].get(b, [])) if cells[key].get(b) else 'not run' for b in builds) + ' |')

if __name__ == '__main__':
    prefix = sys.argv[1]
    jdk = sys.argv[2]
    builds = ['master', 'combined', 'optA', 'optB']
    labels = ['master', '(a)+(b) `signals-combined`', 'option A', 'option B']
    order = [(s, b) for s in ['none', 'before', 'after', 'ign_before', 'ign_after', 'dfl_before'] for b in ['pysleep', 'javasleep', 'busy']]
    table(prefix, builds, labels, jdk, order)
