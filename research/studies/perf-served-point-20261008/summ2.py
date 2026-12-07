import re,collections,statistics as st,sys
d=collections.defaultdict(list)
for l in open('out/rerun-%s.txt'%sys.argv[1]):
    m=re.match(r'rep=(\d+) (\S+)\s+(\S+)\s+p50=\s*([\d.]+)',l)
    if m and m[1]!='0': d[(m[3],m[2])].append(float(m[4]))
    m=re.match(r'rep=(\d+) floor median (\d+)',l)
    if m and m[1]!='0': d[('tcp','floor')].append(float(m[2]))
for l in open('out/rerun-%s-emb.txt'%sys.argv[1]):
    m=re.match(r'rep=(\d+) temp=\d+ embedded\s+(\S+)\s+p50=\s*([\d.]+)',l)
    if m and m[1]!='0': d[(m[2],'embedded')].append(float(m[3]))
for k,v in sorted(d.items()): print(k,len(v),'%.1f [%.1f-%.1f]'%(st.median(v),min(v),max(v)))
