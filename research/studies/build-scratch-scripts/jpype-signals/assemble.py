import re, os, glob, io, contextlib
S = '$BUILD_SCRATCH/jpype-signals'
R = S + '/results'
import report_tables

def stale_sum(path):
    out = {'idle': [0, 0, 0, 0, 0], 'loaded': [0, 0, 0, 0, 0]}  # runs, trials, lost, late, stale
    crashed = {'idle': 0, 'loaded': 0}
    if not os.path.exists(path):
        return None
    txt = open(path, errors='replace').read()
    for m in re.finditer(r'(idle|loaded) run\d+: (.*?) rc=(\d+)', txt, re.S):
        load, body, rc = m.group(1), m.group(2), int(m.group(3))
        r = re.search(r'RESULT (?:mode=\w+ )?trials=(\d+) lost=(\d+) late=(\d+) stale=(\d+)', body)
        if r:
            t, l, la, st = map(int, r.groups())
            o = out[load]; o[0] += 1; o[1] += t; o[2] += l; o[3] += la; o[4] += st
        else:
            crashed[load] += 1
            out[load][0] += 1
            if 'KeyboardInterrupt' in body and 'RESULT' not in body:
                out[load][3] += 1   # old script version: KeyboardInterrupt escaped
    return out, crashed

def stale_table():
    rows = []
    for b, lab in [('combined', '(a)+(b) `cf54049`')]:
        for jdk in ('21', '25'):
            s = stale_sum('%s/stale-%s-jdk%s.txt' % (R, b, jdk))
            if not s:
                continue
            o, crashed = s
            for load in ('idle', 'loaded'):
                runs, trials, lost, late, stale = o[load]
                rows.append('| %s | %s | %s | %d runs, %d trials | %d | %d | %d | %d |' % (lab, jdk, load, runs, trials, lost, late, stale, crashed[load]))
    hdr = '| build | JDK | CPU | runs | lost (SIGINT not noticed in 1 s) | late (KeyboardInterrupt outside the loop) | stale (Java call after the interrupt raised an exception) | child died |\n|---|---|---|---|---|---|---|---|\n'
    return hdr + '\n'.join(rows)

def exc_sum(path):
    if not os.path.exists(path):
        return 'not run'
    txt = open(path, errors='replace').read()
    rcs = re.findall(r' rc=(\d+)', txt)
    res = re.findall(r'RESULT (.*)', txt)
    return '%d runs: exit statuses %s%s' % (len(rcs), ','.join(rcs), ('; ' + '; '.join(res)) if res else '')

def race_sum(path):
    if not os.path.exists(path):
        return 'not run'
    txt = open(path).read()
    p = len(re.findall(r'1 passed', txt)); f = len(re.findall(r'1 failed', txt))
    return '%d passed, %d failed' % (p, f)


def gil_table():
    import collections
    from summarize_term import load
    rows = []
    for jdk in ('21', '25'):
        for b, lab in [('combined', '(a)+(b)'), ('optA', 'option A'), ('optB', 'option B')]:
            f = '%s/gil-%s-jdk%s.jsonl' % (R, b, jdk)
            if not os.path.exists(f):
                continue
            import json
            data = [json.loads(l) for l in open(f)]
            for st in ('none', 'before'):
                sub = [r for r in data if r['state'] == st]
                if sub:
                    rows.append('| JDK %s | %s | %s | %s |' % (jdk, lab, st, report_tables.cell(sub)))
    return '| JDK | build | Python SIGTERM handler | result (5 trials each) |\n|---|---|---|---|\n' + '\n'.join(rows)

def hunt_table():
    import json
    rows = []
    for jdk in ('21', '25'):
        for name, lab in [('master-intTrue', 'master, `interrupt=True`'), ('optA', 'option A'), ('optB', 'option B')]:
            f = '%s/hunt-%s-jdk%s.jsonl' % (R, name, jdk)
            if not os.path.exists(f):
                continue
            data = [json.loads(l) for l in open(f)]
            crashes = sum(1 for r in data if r.get('hs_err'))
            ok = sum(1 for r in data if r.get('rc') == 143)
            rows.append('| JDK %s | %s | %d | %d | %d |' % (jdk, lab, len(data), ok, crashes))
    return '| JDK | build | SIGTERM while the main thread is in `Thread.sleep` | exit 143 | aborted with hs_err |\n|---|---|---|---|---|\n' + '\n'.join(rows)

def ctl_table():
    out = []
    for jdk in ('21', '25'):
        f = 'ctl'
        from summarize_term import load
        rows = load('ctl', 'master', jdk)
        if not rows:
            continue
        import collections
        cells = collections.OrderedDict()
        for r in rows:
            cells.setdefault((r['state'], r['block']), []).append(r)
        for k, v in cells.items():
            out.append('| JDK %s | %s / %s | %s |' % (jdk, k[0], k[1], report_tables.cell(v)))
    return '| JDK | Python handler / main thread | `interrupt=True`, master |\n|---|---|---|\n' + '\n'.join(out)

def suites_summary():
    lines = []
    for jdk in ('21', '25'):
        for b in ('master', 'combined', 'optA', 'optB', 'proto2'):
            f = '%s/suite-%s-jdk%s.txt' % (R, b, jdk)
            if not os.path.exists(f):
                continue
            txt = open(f, errors='replace').read()
            parts = txt.split('## ')
            req = [l for l in txt.splitlines() if re.search(r'\d+ (passed|failed)', l)]
            race = re.findall(r'(\d+) (passed|failed)', txt.split('SignalInterruptRaceTest x10')[-1]) if 'SignalInterruptRaceTest x10' in txt else None
            lines.append((jdk, b, req, race))
    out = []
    for jdk, b, req, race in lines:
        rr = 'n/a'
        if race is not None:
            tail = open('%s/suite-%s-jdk%s.txt' % (R, b, jdk), errors='replace').read().split('SignalInterruptRaceTest x10')[-1]
            rr = '%d passed, %d failed' % (len(re.findall(r'\b1 passed', tail)), len(re.findall(r'\b1 failed', tail)))
        out.append('| JDK %s | %s | %s | %s | %s |' % (jdk, {'master': 'master', 'combined': '`signals-combined`', 'optA': 'option A', 'optB': 'option B', 'proto2': '`signals-proto2`'}[b], req[0].strip('= ') if req else 'n/a', req[1].strip('= ') if len(req) > 1 else 'n/a', rr))
    return '| JDK | build | five requested files | full suite `-n2 --dist loadfile` | `SignalInterruptRaceTest` 10 more runs |\n|---|---|---|---|---|\n' + '\n'.join(out)

def stale2_table():
    rows = []
    labs = {'master': 'master `874a197`', '1499': '#1499 only, (a) `784c50d`', 'combined': '(a)+(b) `cf54049`', 'proto': 'prototype step 1 `22479f2`', 'proto2': 'prototype step 2 `4a75775`'}
    for mode in ('javaloop', 'pyloop'):
        for b in ('master', '1499', 'combined', 'proto', 'proto2'):
            for jdk in ('21', '25'):
                f = '%s/stale2-%s-%s-jdk%s.txt' % (R, mode, b, jdk)
                sm = stale_sum(f)
                if not sm:
                    continue
                o, crashed = sm
                for load in ('idle', 'loaded'):
                    runs, trials, lost, late, stale = o[load]
                    rows.append('| %s | %s | %s | %s | %d | %d | %d | %d | %d |' % (mode, labs[b], jdk, load, trials, lost, late, stale, crashed[load]))
    hdr = '| main thread between interrupts | build | JDK | CPU | trials | lost | late | stale | runs without a result line |\n|---|---|---|---|---|---|---|---|---|\n'
    return hdr + '\n'.join(rows)

if __name__ == '__main__':
    import sys
    text = open(sys.argv[1]).read()
    def tab(prefix, jdk):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            order = [(s, b) for s in ['none', 'before', 'after', 'ign_before', 'ign_after', 'dfl_before'] for b in ['pysleep', 'javasleep', 'busy']]
            report_tables.table(prefix, ['master', 'combined', 'optA', 'optB'], ['master', '(a)+(b)', 'option A', 'option B'], jdk, order)
        return buf.getvalue()
    rep = {
        '@@TABLE_TERM_21@@': tab('term', '21'),
        '@@TABLE_TERM_25@@': tab('term', '25'),
        '@@TABLE_INT_21@@': tab('int', '21'),
        '@@TABLE_INT_25@@': tab('int', '25'),
        '@@STALE@@': stale_table(),
        '@@STALE2@@': stale2_table(),
        '@@GIL@@': gil_table(),
        '@@HUNT@@': hunt_table(),
        '@@CTL@@': ctl_table(),
        '@@SUITES@@': suites_summary(),
        '@@EXC@@': '; '.join('JDK %s: %s' % (j, exc_sum('%s/exc-master-jdk%s.txt' % (R, j))) for j in ('21', '25')),
        '@@RACE_MASTER@@': '; '.join('JDK %s: %s' % (j, race_sum('%s/race-master-jdk%s.txt' % (R, j))) for j in ('21', '25')),
    }
    for k, v in rep.items():
        text = text.replace(k, v)
    open(sys.argv[2], 'w').write(text)
