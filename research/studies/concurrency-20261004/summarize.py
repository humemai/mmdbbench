#!/usr/bin/env python3
"""Tables for SUMMARY.md from out/*.txt. Every number in the tables comes from a RES line of a saved output.
Usage: summarize.py q1 [glob] | q2 [glob] | cond [glob]"""
import glob, os, re, statistics as st, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))


def wilson(k, n, z=1.959964):
    """binomial 95% interval (Wilson score) for k successes in n trials, as fractions"""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, c - h), min(1.0, c + h))


def ratio_stats(a, b, reps=10000, seed=1):
    """ratio of medians median(a)/median(b), bootstrap 95% interval (independent resampling), Mann-Whitney U two-sided p"""
    import numpy as np
    from scipy.stats import mannwhitneyu
    a, b = np.asarray(a, float), np.asarray(b, float)
    rng = np.random.default_rng(seed)
    ra = np.median(rng.choice(a, (reps, len(a))), axis=1)
    rb = np.median(rng.choice(b, (reps, len(b))), axis=1)
    lo, hi = np.percentile(ra / rb, [2.5, 97.5])
    return float(np.median(a) / np.median(b)), float(lo), float(hi), float(mannwhitneyu(a, b, alternative='two-sided').pvalue)


def kv(line):
    return dict(re.findall(r'(\S+?)=(\S+)', line))


def files(pattern):
    return sorted(glob.glob(os.path.join(HERE, 'out', pattern)))


def cond(pattern):
    print('| run | power | sleep | load before/after | cpu0-3 avg MHz (2 s samples) | pkg C | core/pkg throttle deltas cpu0-3 | container mem stall us, peak | host stall us, pswpin |')
    print('|---|---|---|---|---|---|---|---|---|')
    for f in files(pattern):
        t = open(f).read()
        g = lambda rx: (re.search(rx, t) or [None, '?'])[1]
        freq = re.search(r'cpu0=(\d+) cpu1=(\d+) cpu2=(\d+) cpu3=(\d+) load1_mean=([\d.]+)', t)
        thr = re.findall(r'cpu(\d) core\+(\d+) pkg\+(\d+)', t)
        print(f"| {os.path.basename(f)[:-4]} | {g(r'POWER start=(\S+)')}/{g(r'end=(\S+) at')} | {g(r'(no-sleep|SLEPT)')} | {g(r'LOAD before=(\S+)')}/{g(r'after=(\S+) \S+ \S+\n')} | "
              f"{'/'.join(freq.groups()[:4]) if freq else '?'} | {g(r'pkg_temp_C before=(\d+)')}-{g(r'pkg_temp_C before=\d+ after=(\d+)')} | "
              f"{' '.join(c + ':' + a + '/' + b for c, a, b in thr)} | {g(r'bytes: (\S+ \S+)')} | {g(r'MEMPRESS host some_total_us delta=(\d+)')}, {g(r'pswpin delta=(\d+)')} |")


def q1(pattern):
    rows = defaultdict(list)
    why = defaultdict(lambda: defaultdict(int))
    for f in files(pattern):
        run = os.path.basename(f)[:-4]
        for line in open(f):
            if line.startswith('RES arm='):
                d = kv(line)
                rows[(d['arm'], d['mode'], int(d['threads']))].append((run, d))
            m = re.match(r'WHY arm=(\S+) mode=(\S+) threads=(\d+) (\d+) x (\S+): in file \'(\S+?)_(?:N|\d+)_(in|out)_edges', line)
            if m:
                why[(m[1], m[2])][m[7] + '_edges'] += int(m[4])
    runs = sorted({r for v in rows.values() for r, _ in v})
    print('Runs:', ', '.join(runs))
    print()
    print('| arm | retry | threads | failed attempts per delete (each run) | deletes given up (each run) | given up, all runs: k/n, % [95% Wilson] | failed share of commit attempts, all runs [95% Wilson] | longest streak (max) | deletes/s (median) | p99 us (median) |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for arm in ['random-hub', 'private-hub', 'noedge', 'bucket', 'separate']:
        for mode in ['immediate', 'engine3', 'engine100']:
            for T in [1, 2, 3, 4]:
                v = rows.get((arm, mode, T))
                if not v:
                    continue
                per = ' / '.join(d['per_delete'] for _, d in v)
                gu = ' / '.join(f"{int(d['gave_up'])} ({100 * int(d['gave_up']) / int(d['deletes']):.1f}%)" for _, d in v)
                ls = max(int(d['longest_streak']) for _, d in v)
                dps = st.median(float(d['deletes/s']) for _, d in v)
                p99 = st.median(float(d['p99_us']) for _, d in v)
                K = sum(int(d['gave_up']) for _, d in v); N = sum(int(d['deletes']) for _, d in v)
                lo, hi = wilson(K, N)
                F = sum(int(d['failed_attempts']) for _, d in v); A = F + N - K
                flo, fhi = wilson(F, A)
                print(f'| {arm} | {mode} | {T} | {per} | {gu} | {K}/{N}, {100*K/N:.2f}% [{100*lo:.2f}, {100*hi:.2f}] | {F}/{A}, {100*F/A:.1f}% [{100*flo:.1f}, {100*fhi:.1f}] | {ls} | {dps:.0f} | {p99:.0f} |')
    print()
    print('Conflicting file kind, summed over runs and thread counts (WHY lines, top 5 messages per cell):')
    for (arm, mode), d in sorted(why.items()):
        print(f'- {arm} {mode}: ' + ', '.join(f'{k} {v}' for k, v in sorted(d.items())))
    print()
    print('Single deletes over 500 ms (max_ms), by run:')
    for k, v in sorted(rows.items()):
        for run, d in v:
            if float(d['max_ms']) > 500:
                print(f"- {run} {k[0]} {k[1]} threads={k[2]} max_ms={d['max_ms']} deletes/s={d['deletes/s']}")
    print()
    print('Slot-merge statistics (PageManager), summed over runs, by arm and threads > 1:')
    agg = defaultdict(lambda: [0, 0, 0, 0])
    for (arm, mode, T), v in rows.items():
        if T == 1:
            continue
        for _, d in v:
            a = agg[arm]
            a[0] += int(d['stats_cme']); a[1] += int(d['stats_slot_merges']); a[2] += int(d['stats_edge_append_merges']); a[3] += int(d['stats_declined_by_coverage'])
    for arm, a in agg.items():
        print(f'- {arm}: conflicts seen at commit {a[0]}, resolved by the slot merge {a[1]}, by the edge-append merge {a[2]}, merges declined by coverage {a[3]}')


def q2(pattern):
    """ops/s samples per (lane, op, threads): one per round per run (3 rounds per JVM, thread counts interleaved).
    Ratios are median(T threads)/median(1 thread) with a bootstrap 95% interval and a Mann-Whitney U p, per JDK. Round 0 is excluded."""
    samp = defaultdict(list)          # (jdk, lane, op, T) -> [ops/s]
    lat = defaultdict(lambda: defaultdict(list))
    cnt = defaultdict(lambda: defaultdict(int))
    mx = defaultdict(float)
    runs = []
    for f in files(pattern):
        run = os.path.basename(f)[:-4]
        runs.append(run)
        jdk = 'jdk21' if 'jdk21' in run else 'jdk25'
        for line in open(f):
            if not line.startswith('RES lane='):
                continue
            d = kv(line)
            if int(d['round']) == 0:
                continue  # round 0 is the warm-up: writes had none of their own, and its first cells ran 3x to 10x slower
            k = (d['lane'], d['op'])
            T = int(d['threads'])
            samp[(jdk,) + k + (T,)].append(float(d['ops/s']))
            lat[k]['p50', T].append(float(d['p50_us'])); lat[k]['p99', T].append(float(d['p99_us']))
            cnt[k]['fa', T] += int(d['failed_attempts']); cnt[k]['gu', T] += int(d['gave_up'])
            cnt[k]['o100', T] += int(d.get('over100ms', 0)); cnt[k]['o500', T] += int(d.get('over500ms', 0))
            cnt[k]['ls'] = max(cnt[k]['ls'], int(d['longest_streak'])); cnt[k]['n', T] += int(d['ops'])
            mx[k] = max(mx[k], float(d['max_ms']))
    print('Runs:', ', '.join(runs))
    print()
    order = {'graph': ['point', 'hop1', 'hop2', 'hop3f', 'write', 'update', 'delete'], 'docs': ['read', 'insert', 'update', 'delete', 'new_order']}
    keys = sorted({(k[1], k[2]) for k in samp}, key=lambda x: (x[0] != 'graph', order[x[0]].index(x[1])))
    jdks = sorted({k[0] for k in samp}, reverse=True)
    print('| lane | op | JDK | n per thread count | ops/s, 1 thread (median) | 2 vs 1: ratio of medians [bootstrap 95%], MWU p | 4 vs 1: ratio of medians [bootstrap 95%], MWU p |')
    print('|---|---|---|---|---|---|---|')
    for lane, op in keys:
        for jdk in jdks:
            a1 = samp.get((jdk, lane, op, 1))
            if not a1:
                continue
            cells = []
            for T in (2, 4):
                aT = samp.get((jdk, lane, op, T))
                if aT:
                    r, lo, hi, pv = ratio_stats(aT, a1)
                    cells.append(f'{r:.2f}x [{lo:.2f}, {hi:.2f}], p={pv:.2g}')
                else:
                    cells.append('-')
            n = '/'.join(str(len(samp.get((jdk, lane, op, T), []))) for T in (1, 2, 4))
            print(f'| {lane} | {op} | {jdk} | {n} | {st.median(a1):.0f} | {cells[0]} | {cells[1]} |')
    print()
    print('| lane | op | p50 us 1/2/4 (median) | p99 us 1/2/4 (median) | failed attempts / operations, 1/2/4 | given up 1/2/4 | longest streak | ops over 100 ms, 1/2/4 | over 500 ms, 1/2/4 | max ms |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for k in keys:
        L, C = lat[k], cnt[k]
        md = lambda m: '/'.join(f"{st.median(L[m, T]):.0f}" if L[m, T] else '-' for T in (1, 2, 4))
        tr = lambda m: '/'.join(str(C[m, T]) for T in (1, 2, 4))
        fa = '/'.join(str(C['fa', T]) for T in (1, 2, 4)) + ' of ' + '/'.join(str(C['n', T]) for T in (1, 2, 4))
        print(f"| {k[0]} | {k[1]} | {md('p50')} | {md('p99')} | {fa} | {tr('gu')} | {C['ls']} | {tr('o100')} | {tr('o500')} | {mx[k]:.0f} |")


if __name__ == '__main__':
    what = sys.argv[1]
    pat = sys.argv[2] if len(sys.argv) > 2 else {'q1': 'delretry-98a1-jdk*-r*.txt', 'q2': 'scalemix-*.txt', 'cond': '*.txt'}[what]
    {'q1': q1, 'q2': q2, 'cond': cond}[what](pat)
