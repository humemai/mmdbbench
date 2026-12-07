import re, struct, sys, os
f32 = lambda u: struct.unpack('<f', struct.pack('<I', u))[0]
for src in sys.argv[2:]:
    t = open(src, encoding='utf-8', errors='replace').read().replace('\r', '')
    asm = open(sys.argv[1] + '/' + os.path.basename(src) + '.asm').read().split('\n')
    ins = [(int(m.group(1), 16), re.sub(r'\s+', ' ', m.group(2))) for l in asm if (m := re.match(r'^\s*([0-9a-f]+):\t(.*)$', l))]
    pc = int(re.search(r'pc=0x([0-9a-f]+)', t).group(1), 16)
    k = next(i for i, (a, _) in enumerate(ins) if a == pc)
    X = {}
    for m in re.finditer(r'^\s*XMM\[(\d+)\]=0x([0-9a-f]{16}) 0x([0-9a-f]{16})', t, re.M):
        hi, lo = int(m.group(2), 16), int(m.group(3), 16)
        X[int(m.group(1))] = [f32(lo & 0xffffffff), f32(lo >> 32), f32(hi & 0xffffffff), f32(hi >> 32)]
    ex = [i for i in range(k) if ins[i][1].startswith('vextractf64x4')][-3:]
    full = next(int(re.match(r'vextractf128 xmm(\d+),', s).group(1)) for a, s in ins[ex[2]:ex[2]+12] if s.startswith('vextractf128'))
    part = None
    for m in re.finditer(r'^R[A-Z0-9]+ ?=0x[0-9a-f]+ is an oop: \[F[^\n]*\n[^\n]*\n\n - length: (\d+)\n((?: -\s+\d+: \S+\n)+)', t, re.M):
        v = [float(x) for x in re.findall(r':\s+(\S+)', m.group(2))]
        if all(abs(v[i] - X[10][i]) < 1e-6 for i in range(4)):
            part = (round(sum(x * x for x in v), 3), len(v), int(m.group(1)))
    day = re.search(r'^Time: \w+ (\w+ +\d+)', t, re.M).group(1)
    cpu = re.search(r'^Host: (.*?),', t, re.M).group(1).strip()
    build = re.search(r'\(10\.0\.(26100\.\d+)\)', t).group(1)
    jre = re.search(r'Corretto-([\d.]+)', t).group(1)
    gc = re.findall(r'^Event: ([\d.]+) Executing safepoint VM operation: G1\w+ \([^)]*\) done', t, re.M)
    ev = re.search(r'^Event: ([\d.]+) Thread \S+ Implicit null exception at 0x%016x' % pc, t, re.M)
    fr = re.search(r'^# J \d+ c2 (\S+?)\(', t, re.M).group(1).split('.')
    si = re.search(r'^siginfo:.*', t, re.M).group(0).split(', ')[-1]
    el = re.search(r'elapsed time: ([\d.]+)', t).group(1)
    coh = bool(re.search(r'UseCompactObjectHeaders\s*=\s*true', t))
    print(os.path.basename(src), '|', day, '|', cpu, '|', build, '|', jre, '|', '.'.join(fr[-2:]), '|', si)
    print('    fault:', ins[k-1][1], ';', ins[k][1], '| gc done', gc[-1] if gc else None, 'fault', ev.group(1) if ev else None, 'age', el, '| norm', round(sum(X[full]), 3), '| partial (sum, printed, length)', part, '| COH', coh)
