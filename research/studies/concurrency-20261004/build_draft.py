#!/usr/bin/env python3
"""Fills drafts-src/draft-1-edge-segment-false-conflict.md.in from saved outputs: the code block is the file that ran
(src/EdgeDeleteConflict.java, byte for byte), every number comes from out/rerun-422a5f6e9c/edc-422a-*.txt (the re-run on
newest main 422a5f6e9c, cores 4-5, rr_run.sh), out/edc-0bb7-*.txt (the first runs, 0bb737d458, cores 0-3), or
out/delretry-*.txt."""
import glob, os, re

H = os.path.dirname(os.path.abspath(__file__))


def prog_out(tag):
    """the program's own lines from out/TAG.txt (run.sh's header lines and stderr excluded)"""
    sub = 'rerun-422a5f6e9c' if tag.startswith('edc-422a-') else ''
    lines = open(os.path.join(H, 'out', sub, tag + '.txt')).read().splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith('ArcadeDB '))
    return [l for l in lines[i:] if not l.startswith('  [stderr]')]


def arm(lines, name):
    l = next(l for l in lines if l.startswith(name + ' '))
    d = {k: int(v) for k, v in re.findall(r'(deletes|attempts|failed_to_caller)=(\d+)', l)}
    d['pct'] = float(re.search(r'\(([\d.]+)%\)', l)[1])
    m = re.search(r'conflicts at commit=(\d+), rebased by the slot merge=(\d+), by the edge-append merge=(\d+)', l)
    d['cme'], d['slot'], d['append'] = map(int, m.groups())
    return d


def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return max(0.0, c - h), min(1.0, c + h)


def pct(k, n):
    lo, hi = wilson(k, n)
    return f'{100 * k / n:.1f}% [{100 * lo:.1f}%, {100 * hi:.1f}%]'


def main():
    t = open(os.path.join(H, 'drafts-src', 'draft-1-edge-segment-false-conflict.md.in')).read()
    code = open(os.path.join(H, 'src', 'EdgeDeleteConflict.java')).read().rstrip('\n')
    NEW, SHA = '422a', '422a5f6e9c'
    tags = {j: [f'{NEW}-{j}-t2', f'{NEW}-{j}-t2-r2', f'{NEW}-{j}-t2-r3'] for j in ('jdk25', 'jdk21')}
    old = {j: [f'0bb7-{j}-t2', f'0bb7-{j}-t2-r2', f'0bb7-{j}-t2-r3'] for j in ('jdk25', 'jdk21')}
    o = {k: prog_out('edc-' + k) for k in tags['jdk25'] + tags['jdk21'] + [f'{NEW}-jdk25-t4', f'{NEW}-jdk21-t4'] + old['jdk25'] + old['jdk21']}
    pool = {}
    for j in ('jdk25', 'jdk21'):
        for a in ('edges', 'no-edges', 'edges-bucket'):
            rs = [arm(o[k], a) for k in tags[j]]
            pool[j, a] = (sum(r['failed_to_caller'] for r in rs), sum(r['deletes'] for r in rs), [r['failed_to_caller'] for r in rs])
    first25 = tags['jdk25'][0]
    e25, n25, b25 = arm(o[first25], 'edges'), arm(o[first25], 'no-edges'), arm(o[first25], 'edges-bucket')
    f4_25, f4_21 = arm(o[f'{NEW}-jdk25-t4'], 'edges'), arm(o[f'{NEW}-jdk21-t4'], 'edges')
    ctrl_k = sum(pool[j, a][0] for j in ('jdk25', 'jdk21') for a in ('no-edges', 'edges-bucket'))
    ctrl_n = sum(pool[j, a][1] for j in ('jdk25', 'jdk21') for a in ('no-edges', 'edges-bucket'))
    for k in (f'{NEW}-jdk25-t4', f'{NEW}-jdk21-t4'):
        for a in ('no-edges', 'edges-bucket'):
            ctrl_k += arm(o[k], a)['failed_to_caller']; ctrl_n += arm(o[k], a)['deletes']
    streak = 0
    for f in glob.glob(os.path.join(H, 'out', 'delretry-98a1-jdk*-r*.txt')):
        for l in open(f):
            m = re.match(r'RES arm=(random-hub|private-hub) mode=engine100 threads=([234]) .* gave_up=(\d+) .*longest_streak=(\d+)', l)
            if m:
                assert m[3] == '0', l
                streak = max(streak, int(m[4]))
    k25, nn25, per25 = pool['jdk25', 'edges']; k21, nn21, per21 = pool['jdk21', 'edges']
    ok = {j: (sum(arm(o[k], 'edges')['failed_to_caller'] for k in old[j]), sum(arm(o[k], 'edges')['deletes'] for k in old[j])) for j in ('jdk25', 'jdk21')}
    jv = {j: re.search(r'Java (\S+),', o[tags[j][0]][0])[1] for j in ('jdk25', 'jdk21')}
    assert all(SHA in o[k][0] for k in tags['jdk25'] + tags['jdk21'] + [f'{NEW}-jdk25-t4', f'{NEW}-jdk21-t4']), 'build stamp'
    lo_all = min(k25 / nn25, k21 / nn21); hi_all = max(k25 / nn25, k21 / nn21)
    rep = {
        'GIVEUP_2T': f'{100 * lo_all:.0f}% to {100 * hi_all:.0f}%' if round(100 * lo_all) != round(100 * hi_all) else f'{100 * lo_all:.0f}%',
        'EDGES_SENTENCE': f'With 2,000 vertices per thread and three runs per JDK on newest main (n = {nn25:,} deletes per JDK), {k25:,} deletes failed to the caller with `ConcurrentModificationException` after their three attempts on JDK 25 ({pct(k25, nn25)}; per run {", ".join(map(str, per25))} of {nn25 // 3:,}) and {k21:,} on JDK 21 ({pct(k21, nn21)}; per run {", ".join(map(str, per21))}). Intervals are 95% Wilson score intervals for a binomial proportion; no ratio is claimed.',
        'NOEDGE_MERGES': f'{n25["slot"]:,} of its {n25["cme"]:,}',
        'CONTROLS': f'{ctrl_k} of {ctrl_n:,} control deletes failed over all runs (95% interval 0% to {100 * wilson(ctrl_k, ctrl_n)[1]:.3f}%)',
        'EDGE_MERGES_SENTENCE': f'in the first JDK 25 run (the output below), the page version check failed {e25["cme"]:,} times at commit in the edges arm and the merges rebased {e25["slot"]:,} of those pages (slot merge) and {e25["append"]:,} (edge-append merge); without edges they rebased {n25["slot"]:,} of {n25["cme"]:,}, and with one bucket per thread {b25["slot"]:,} of {b25["cme"]:,}. The counters are `PageManager.getStats()` fields (`concurrentModificationExceptions`, `txPageSlotMerges`, `edgeAppendMerges`), read before and after each arm.',
        'CODE_INTRO': 'One file against the engine API, no server. Arguments: a database path, the vertices per thread, and the thread count.',
        'CODE': code,
        'OUT_NEW_25': '\n'.join(o[tags['jdk25'][0]]),
        'OUT_NEW_21': '\n'.join(o[tags['jdk21'][0]]),
        'SHA': SHA,
        'JV25': jv['jdk25'],
        'JV21': jv['jdk21'],
        'MORE_THREADS': f'With four threads (argument 4, one run per JDK, n = {f4_25["deletes"]:,} deletes each), {f4_25["failed_to_caller"]:,} deletes failed to the caller on JDK 25 ({pct(f4_25["failed_to_caller"], f4_25["deletes"])}) and {f4_21["failed_to_caller"]:,} on JDK 21 ({pct(f4_21["failed_to_caller"], f4_21["deletes"])}). JDK 25:\n\n```\n' + '\n'.join(o[f'{NEW}-jdk25-t4']) + '\n```\n\nThe same program on `0bb737d458`, in an earlier session and a container with four cores instead of two, failed somewhat more of the edges deletes and none of the control deletes (two threads, three runs per JDK: ' + ' and '.join(pct(*ok[j]) for j in ('jdk25', 'jdk21')) + ' on JDK 25 and 21). None of the 87 commits between the two builds changes `LocalBucket`, `EdgeLinkedList`, `TransactionContext`, or `PageManager`.',
        'STREAK_100': f'{streak} in a larger harness of ours (not shown) at 2 to 4 threads on 98a1fd8134',
    }
    for k, v in rep.items():
        t = t.replace('{{' + k + '}}', v)
    assert '{{' not in t, re.findall(r'\{\{\w+\}\}', t)
    assert '\u2014' not in t and '\u2013' not in t, 'em or en dash'
    open(os.path.join(H, 'draft-1-edge-segment-false-conflict.md'), 'w').write(t)
    print('wrote draft-1-edge-segment-false-conflict.md; control failures:', ctrl_k, 'of', ctrl_n)


if __name__ == '__main__':
    main()
