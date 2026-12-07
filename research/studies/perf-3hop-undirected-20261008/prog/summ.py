import sys, statistics as st, collections
for f in sys.argv[1:]:
    d=collections.defaultdict(list); ans={}
    for l in open(f):
        if l[0]=='#' or l.startswith('variant'): continue
        v,i,ms,a=l.split(); d[v].append(float(ms)); ans.setdefault(v,{})[i]=int(a)
    print(f)
    for v in d: print(f"  {v:14s} median {st.median(d[v]):9.3f}  mean {st.mean(d[v]):9.3f}  sum_ans {sum(ans[v].values()):9d}")
