import re, sys
B = '$BUILD_SCRATCH/'
logs = [B+'crash-352-20261123/run43137532222-py314/AppData/Local/arcadedb/log/hs_err_pid9876.log',
        B+'crash-352-20261123/run45119638025-py311/AppData/Local/arcadedb/log/hs_err_pid5840.log',
        sys.argv[1], B+'bind530-crash/crash/AppData/Local/arcadedb/log/hs_err_pid8652.log']
for src in logs:
    t = open(src, encoding='utf-8', errors='replace').read().replace('\r', '')
    print('=====', src.split('/')[-1])
    for m in re.finditer(r'^(R[A-Z0-9]+)=0x([0-9a-f]+) is an oop: \[F[^\n]*\n[^\n]*\n\n - length: (\d+)\n((?: -\s+\d+: \S+\n)+)', t, re.M):
        v = [float(x) for x in re.findall(r':\s+(\S+)', m.group(4))]
        sq = [x*x for x in v]; ch = len(v)//16
        low = [round(sum(sq[16*c+j] for c in range(ch)), 6) for j in range(4)]
        upper = round(sum(sq[16*c+off+j] for c in range(ch) for off in (4, 8, 12) for j in range(4)), 6)
        print(f'   {m.group(1)}: float[{m.group(3)}], printed {len(v)}; sum of squares of printed = {sum(sq):.6f}; low lanes {low} (sum {sum(low):.6f}); upper lanes {upper}; v[0..3]={v[:4]}')
