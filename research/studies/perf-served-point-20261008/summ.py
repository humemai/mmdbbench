import re,collections,statistics as st,sys
for tag in sys.argv[1:]:
    d=collections.defaultdict(list)
    for l in open('out/rounds-%s.txt'%tag):
        m=re.match(r'rep=(\d+) load=\S+ (\S+)\s+(\S+)\s+p50=\s*([\d.]+)',l)
        if m and m[1]!='0': d[(m[3],m[2])].append(float(m[4]))
    print(tag,' '.join('%s/%s=%.1f'%(k[0],k[1],st.median(v)) for k,v in sorted(d.items())))
