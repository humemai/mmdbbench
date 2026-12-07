import re, sys, os
for src in sys.argv[2:]:
    t = open(src, encoding='utf-8', errors='replace').read().replace('\r', '')
    asm = open(sys.argv[1] + '/' + os.path.basename(src) + '.asm').read().split('\n')
    ins = [(int(m.group(1), 16), re.sub(r'\s+', ' ', m.group(2))) for l in asm if (m := re.match(r'^\s*([0-9a-f]+):\t(.*)$', l))]
    pc = int(re.search(r'pc=0x([0-9a-f]+)', t).group(1), 16); k = next(i for i, (a, _) in enumerate(ins) if a == pc)
    reg = re.search(r'(xmm\d+)', ins[k-1][1]).group(1)
    maps = [(int(a, 16), v) for a, v in re.findall(r'^\s+0x([0-9a-f]{16}): ; ImmutableOopMap \{(.*)\}', t, re.M)]
    polls = [a for a, s in ins if re.match(r'test DWORD PTR \[r[a-z0-9]+\],eax', s)]
    res = []
    for a in polls:
        near = [(m, v) for m, v in maps if abs(m - a) <= 4]
        res.append(bool(near) and re.search(rf'\b{reg}=(Narrow)?Oop', near[0][1]) is not None)
    writes = [s for a, s in ins if re.match(rf'v?mov\w* [xyz]mm{reg[3:]}\b', s) or re.match(rf'\w+ [xyz]mm{reg[3:]}\b', s)]
    print(os.path.basename(src), reg, 'polls', len(polls), 'listed at', sum(res), '| writes to it:', writes)
