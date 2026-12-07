import re, sys, struct
B = '$BUILD_SCRATCH/'
logs = [B+'crash-352-20261123/run43137532222-py314/AppData/Local/arcadedb/log/hs_err_pid9876.log',
        B+'crash-352-20261123/run45119638025-py311/AppData/Local/arcadedb/log/hs_err_pid5840.log',
        sys.argv[1], B+'bind530-crash/crash/AppData/Local/arcadedb/log/hs_err_pid8652.log']
f = lambda u: struct.unpack('<f', struct.pack('<I', u))[0]
for src in logs:
    t = open(src, encoding='utf-8', errors='replace').read().replace('\r', '')
    print('=====', src.split('/')[-1])
    X = {}
    for m in re.finditer(r'^\s*XMM\[(\d+)\]=0x([0-9a-f]{16}) 0x([0-9a-f]{16})', t, re.M):
        hi, lo = int(m.group(2), 16), int(m.group(3), 16)
        X[int(m.group(1))] = [f(lo & 0xffffffff), f(lo >> 32), f(hi & 0xffffffff), f(hi >> 32)]
    asm = open(src.split('/')[-1] + '.asm').read().split('\n')
    ins = [(int(m.group(1), 16), re.sub(r'\s+', ' ', m.group(2))) for l in asm if (m := re.match(r'^\s*([0-9a-f]+):\t(.*)$', l))]
    pc = int(re.search(r'pc=0x([0-9a-f]+)', t).group(1), 16)
    k = next(i for i, (a, _) in enumerate(ins) if a == pc)
    ex = [i for i in range(k) if ins[i][1].startswith('vextractf64x4')][-3:]
    print('  reduction code:'); [print('    ', s) for a, s in ins[ex[0]:ex[0]+34]] if '--asm' in sys.argv else None
    accs = [int(re.search(r'zmm(\d+)', ins[i][1]).group(1)) for i in ex]
    print('  accumulators (norm B, dot, norm A):', accs)
    # third reduction: which xmm holds the 128-bit full reduction
    seg = [s for a, s in ins[ex[2]:ex[2]+12]]
    m128 = next(re.match(r'vextractf128 (xmm\d+),', s).group(1) for s in seg if s.startswith('vextractf128'))
    full = int(m128[3:])
    lowacc = accs[2]
    mul = next(s for a, s in ins[ex[2]:ex[2]+14] if s.startswith('vmulss'))
    p = int(re.match(r'vmulss xmm(\d+)', mul).group(1))
    print('  ', mul, '-> product normA*normB =', round(X[p][0], 6), '(1.0 expected for unit vectors)')
    print('   low 128 of norm-A accumulator xmm%d:' % lowacc, [round(v, 6) for v in X[lowacc]], 'sum', round(sum(X[lowacc]), 6))
    print('   all-lane reduction      xmm%d:' % full, [round(v, 6) for v in X[full]], 'sum', round(sum(X[full]), 6))
    na = sum(X[full]); print('   => normA =', round(na, 6), ' normB = product/normA =', round(X[p][0]/na, 6))
    # float arrays that the report dumped
    for m in re.finditer(r'^(R[A-Z0-9]+)=0x([0-9a-f]+) is an oop: \[F[^\n]*\n[^\n]*\n\n - length: (\d+)\n((?: -\s+\d+: \S+\n)+)', t, re.M):
        v = [float(x) for x in re.findall(r':\s+(\S+)', m.group(4))]
        if len(v) != 384: print('  ', m.group(1), 'array printed only', len(v)); continue
        sq = [x*x for x in v]
        for tail in (336, 368, 320):
            low = [sum(sq[16*c+j] for c in range(24)) for j in range(4)]
            red = [low[j] + sum(sq[16*c+off+j] for c in range(tail//16, 24) for off in (4, 8, 12)) for j in range(4)]
            if tail == 336:
                intact = [sum(sq[16*c+off+j] for c in range(24) for off in (0, 4, 8, 12)) for j in range(4)]
                print('   array in', m.group(1), ': true sum of squares', round(sum(sq), 6))
                print('     predicted low 128      ', [round(x, 6) for x in low])
                print('     predicted if intact    ', [round(x, 6) for x in intact])
            print('     predicted if upper 384 bits zeroed before element', tail, [round(x, 6) for x in red], 'sum', round(sum(red), 6))
