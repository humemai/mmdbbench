import sys, collections, statistics as st
f=sys.argv[1]; t=collections.defaultdict(dict); a=collections.defaultdict(dict)
for l in open(f):
    if l[0]=='#' or l.startswith('variant'): continue
    v,i,ms,n=l.split(); t[v][i]=float(ms); a[v][i]=int(n)
ids=list(t['dir_h3paths'])
for d in ('dir','und'):
    P=sum(a[d+'_h3paths'].values()); T=sum(t[d+'_h3paths'].values()); T2=sum(t[d+'_h3f'].values())
    print(f"{d}: paths {P}, h3paths {T:.0f} ms = {T/P*1000:.3f} us/path; h3f {T2:.0f} ms = {T2/P*1000:.3f} us/path; zero-path starts {sum(1 for i in ids if a[d+'_h3paths'][i]==0)}; p50 ms h3f {st.median(t[d+'_h3f'].values()):.2f}")
r=[t['und_h3f'][i]/t['dir_h3f'][i] for i in ids if a['dir_h3paths'][i]>0]
print('per-id time ratio und/dir h3f: median %.1f  mean-of-sums %.1f; path ratio total %.1f'%(st.median(r), sum(t['und_h3f'].values())/sum(t['dir_h3f'].values()), sum(a['und_h3paths'].values())/sum(a['dir_h3paths'].values())))
