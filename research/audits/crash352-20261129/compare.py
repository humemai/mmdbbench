import re, sys, subprocess, os
for src in sys.argv[2:]:
    t = open(src, encoding='utf-8', errors='replace').read().replace('\r', '')
    L = t.split('\n')
    def first(rx):
        m = re.search(rx, t, re.M); return m.group(0).strip() if m else None
    pc = int(re.search(r'pc=0x([0-9a-f]+)', t).group(1), 16)
    print('=====', src.split('crash352')[-1] if 'crash352' in src else src)
    for rx in [r'^# JRE version.*', r'^Host:.*', r'^Time:.*', r'^siginfo:.*', r'^Current thread.*?\]', r'^# J \d+ c2 \S+', r'^ *bool UseCompactObjectHeaders.*', r'^ *bool UseFPUForSpilling.*', r'avx512[a-z0-9_]*']:
        print('  ', first(rx))
    cl = first(r'^Command Line:.*'); print('   COH on cmdline:', '+UseCompactObjectHeaders' in cl)
    regs = dict(re.findall(r'\b(R[A-Z0-9]{1,2})=(0x[0-9a-f]{16})', t.split('Registers:')[1].split('Register to memory')[0]))
    print('   regs', ' '.join(f'{k}={int(v,16):#x}' for k, v in regs.items()))
    for sec, n in (('VM Operations', 3), ('Internal exceptions', 1), ('GC Heap Usage History', 0)):
        i = next(k for k, l in enumerate(L) if l.startswith(sec + ' ('))
        j = i + 1
        while j < len(L) and L[j].strip(): j += 1
        ev = [l for l in L[i+1:j] if l.startswith('Event:')]
        for l in ev[-n:] if n else []: print('  ', sec[:6], l[:150])
    # machine code of the nmethod containing pc
    start = next(k for k, l in enumerate(L) if l == '[MachCode]'); end = next(k for k, l in enumerate(L) if l == '[/MachCode]')
    buf = bytearray(); base = None; maps = []; lastaddr = None
    for ln in L[start+1:end]:
        m = re.match(r'^\s+0x([0-9a-f]{16}): ((?:[0-9a-f]{2,4}(?: \| | )?)+)\s*$', ln)
        if m:
            a = int(m.group(1), 16)
            if base is None: base = a
            assert a - base == len(buf)
            buf += bytes.fromhex(m.group(2).replace('|', '').replace(' ', ''))
            continue
        m = re.match(r'^\s+0x([0-9a-f]{16}): ; ImmutableOopMap \{(.*)\}', ln)
        if m: maps.append((int(m.group(1), 16), m.group(2)))
    out = os.path.join(sys.argv[1], os.path.basename(src) + '.bin'); open(out, 'wb').write(buf)
    asm = subprocess.run(['objdump', '-D', '-b', 'binary', '-mi386:x86-64', '-M', 'intel', '--no-show-raw-insn', f'--adjust-vma={base:#x}', out], capture_output=True, text=True, check=True).stdout.split('\n')
    open(out[:-4] + '.asm', 'w').write('\n'.join(asm))
    ins = [(int(m.group(1), 16), m.group(2)) for l in asm if (m := re.match(r'^\s*([0-9a-f]+):\t(.*)$', l))]
    k = next(i for i, (a, _) in enumerate(ins) if a == pc)
    print(f'   nmethod code {len(buf)} bytes, fault at +{pc-base:#x}')
    for a, s in ins[k-9:k+1]: print(('   => ' if a == pc else '      ') + s)
    mm = re.search(r'\[(r[a-z0-9]+)\+', ins[k][1]).group(1)
    src_x = None
    for a, s in reversed(ins[:k]):
        m = re.match(rf'vmovq\s+{mm},(xmm\d+)', s)
        if m: src_x = m.group(1); break
    print('   base register', mm, 'loaded from', src_x)
    if src_x:
        num = src_x
        print('   all instructions naming', num, ':', [s for a, s in ins if re.search(rf'[xyz]mm{num[3:]}\b', s)])
        polls = [(a, s) for a, s in ins if re.match(r'test\s+DWORD PTR \[r[a-z0-9]+\],eax', s)]
        for a, s in polls:
            om = next((v for ad, v in maps if a <= ad <= a + 8), None)
            om = om if om is not None else next((v for ad, v in reversed(maps) if ad <= a and a - ad < 16), None)
            print(f'      poll +{a-base:#x}: {num} in oopmap = {om is not None and (num + "=Oop") in om}')
    wide = sorted({int(x) for _, s in ins for x in re.findall(r'[xyz]mm(\d+)', s) if int(x) >= 16})
    print('   upper-bank registers used:', wide)
    print('   upper-bank oops in oopmaps:', sorted({x for _, v in maps for x in re.findall(r'(xmm(?:1[6-9]|2\d|3[01]))=(?:Narrow)?Oop', v)}))
