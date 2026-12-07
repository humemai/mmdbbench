"""Fill report.tmpl.md with tables computed from the crash reports and the job list."""
import math, os, re, struct, sys

here, jobs_tsv, out = sys.argv[1], sys.argv[2], sys.argv[3]
B = '$BUILD_SCRATCH/'
LOGS = [
    ('43137532222', B + 'crash-352-20261123/run43137532222-py314/AppData/Local/arcadedb/log/hs_err_pid9876.log'),
    ('45119638025', B + 'crash-352-20261123/run45119638025-py311/AppData/Local/arcadedb/log/hs_err_pid5840.log'),
    ('45479829213', here + '/run45479829213/x/AppData/Local/arcadedb/log/hs_err_pid3168.log'),
    ('46222977851', B + 'bind530-crash/crash/AppData/Local/arcadedb/log/hs_err_pid8652.log'),
]
f32 = lambda u: struct.unpack('<f', struct.pack('<I', u))[0]
rows = []
for run, src in LOGS:
    t = open(src, encoding='utf-8', errors='replace').read().replace('\r', '')
    date = re.search(r'^Time: \w+ (\w+ +\d+) [\d:]+ (\d{4})', t, re.M)
    day = '2026-11-%02d' % int(date.group(1).split()[1])
    cpu = re.search(r'^Host: (.*?),', t, re.M).group(1)
    cpu = 'EPYC ' + re.search(r'EPYC (\w+)', cpu).group(1) if 'EPYC' in cpu else 'Xeon ' + re.search(r'(\d{4}\w)', cpu).group(1)
    build = re.search(r'\(10\.0\.(26100\.\d+)\)', t).group(1)
    pc = int(re.search(r'pc=0x([0-9a-f]+)', t).group(1), 16)
    asm = open(here + '/' + os.path.basename(src) + '.asm').read().split('\n')
    ins = [(int(m.group(1), 16), m.group(2)) for l in asm if (m := re.match(r'^\s*([0-9a-f]+):\t(.*)$', l))]
    k = next(i for i, (a, _) in enumerate(ins) if a == pc)
    reg = re.search(r'(xmm\d+)', ins[k - 1][1]).group(1)
    gc = [float(x) for x in re.findall(r'^Event: ([\d.]+) Executing safepoint VM operation: G1CollectForAllocation \(G1 Evacuation Pause\) done', t, re.M)][-1]
    ev = float(re.search(r'^Event: ([\d.]+) Thread \S+ Implicit null exception at 0x%016x' % pc, t, re.M).group(1))
    X = {}
    for m in re.finditer(r'^\s*XMM\[(\d+)\]=0x([0-9a-f]{16}) 0x([0-9a-f]{16})', t, re.M):
        hi, lo = int(m.group(2), 16), int(m.group(3), 16)
        X[int(m.group(1))] = [f32(lo & 0xffffffff), f32(lo >> 32), f32(hi & 0xffffffff), f32(hi >> 32)]
    norm = sum(X[12])
    cand = []
    for m in re.finditer(r'^R[A-Z0-9]+=0x[0-9a-f]+ is an oop: \[F[^\n]*\n[^\n]*\n\n - length: 384\n((?: -\s+\d+: \S+\n)+)', t, re.M):
        v = [float(x) for x in re.findall(r':\s+(\S+)', m.group(1))]
        if all(abs(v[i] - X[10][i]) < 1e-6 for i in range(4)):
            cand.append(v)
    assert cand, src
    v = cand[0]
    partial = sum(x * x for x in v)
    assert norm < partial
    rows.append((day, run, cpu, build, reg, gc, ev, norm, len(v), partial))

tab = ['| Date | Run | CPU | Windows build | Register | GC pause ended (s) | Fault logged (s) | Squared norm the code computed | Sum of squares, first elements only |',
       '|---|---|---|---|---|---|---|---|---|']
for d, r, c, b, reg, gc, ev, n, ln, p in rows:
    tab.append(f'| {d} | `{r}` | {c} | {b} | `{reg}` | {gc:.3f} | {ev:.3f} | {n:.3f} | {p:.3f} (first {ln} of 384) |')

jobs = [l.rstrip('\n').split('\t') for l in open(jobs_tsv) if l.strip()]
jobs = list({j[2]: j for j in jobs}.values())
n = len(jobs)
failed = [j for j in jobs if j[3] == 'failure']
known = {'42789429856', '43137532222', '45119638025', '45479829213', '46222977851'}
seen = sorted({j[0] for j in jobs} & known)
crashed_jobs = [j for j in jobs if j[0] in known and j[3] == 'failure']
days = sorted(j[4][:10] for j in jobs)
k = 5
p = k / n
z = 1.96
c = (p + z * z / (2 * n)) / (1 + z * z / n)
h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
lo, hi = c - h, c + h
n95 = lambda q: math.ceil(math.log(0.05) / math.log(1 - q))
rate = [f'### How many repeats', '',
        f'Counted through the API: {n} `windows/amd64` example jobs of `test-python-examples.yml` and `release-jvm.yml` ran to success or failure from {days[0]} to {days[-1]} (all attempts, all `windows-2025`); {len(failed)} of them failed. {len(seen)} of the 5 known crash runs are in that list, {len(crashed_jobs)} as failed jobs. With 5 crashes that is about {100 * p:.1f}% per job (95% Wilson interval {100 * lo:.1f}% to {100 * hi:.1f}%). It is a rough figure: not every one of those failures or passes was checked for a crash line, hosts without AVX-512 cannot crash, and a job is several JVMs, so one loop turn of one example may well crash less often than a job does.', '',
        '| Crash chance per repeat in arm A | Repeats for a 95% chance of at least one crash | Repeats per arm to expect 8 crashes in A (enough for A against a clean B) |',
        '|---|---|---|']
for label, q in ((f'{100 * p:.1f}% (the per-job figure)', p), (f'{100 * p / 3:.1f}% (a third of it)', p / 3), (f'{100 * hi:.1f}% (upper end)', hi), (f'{100 * lo:.1f}% (lower end)', lo)):
    rate.append(f'| {label} | {n95(q)} | {math.ceil(8 / q)} |')
rate += ['', 'Plan: start with 200 repeats of arm A. If it shows at least 2 crashes, size the arms from that measured rate; stop when A has 8 or more and B has none (by Fisher\'s exact test, 8 against 0 at equal sizes is below p = 0.01). Zero crashes in N repeats of B bounds its rate below about 3/N at 95%.', '',
         'To raise the rate, add `-Xmn16m` to every arm (more G1 pauses, so more polls taken inside this loop). This is a guess about the rate; check it on arm A first. Also record any non-crash difference you can (recall of the built index against exact search), since silent damage is the larger risk.']

text = open(here + '/report.tmpl.md', encoding='utf-8').read()
for key, val in (('{EVIDENCE_TABLE}', '\n'.join(tab)), ('{RATE_SECTION}', '\n'.join(rate))):
    assert text.count(key) == 1, key
    text = text.replace(key, val)
blocks = re.findall(r'```python\n(.*?)```', text, re.S)
for i, b in enumerate(blocks):
    compile(b, f'sketch{i}', 'exec')
assert chr(0x2014) not in text
open(out, 'w', encoding='utf-8').write(text)
print('\n'.join(tab))
print('\n'.join(rate[:12]))
print('python blocks compiled:', len(blocks))
print('known runs seen:', seen)
for j in jobs:
    if j[0] in known:
        print('  known', j[0], 'attempt', j[1], j[3], j[7])
for j in failed:
    if j[0] not in known:
        print('  other failure', j[0], j[1], j[4], j[8] if len(j) > 8 else '')
