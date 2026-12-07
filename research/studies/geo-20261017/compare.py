# compare.py <outdir>: idx vs scan vs shapely (planar, degrees); boundary-ambiguous points listed apart.
import sys, re, collections
import shapely.wkt as sw
from shapely.geometry import Point
d=sys.argv[1]
pts={int(l.split("\t")[0]):l.split("\t")[1].strip() for l in open(d+"/in/pts.tsv")}
dele={int(l) for l in open(d+"/in/del.txt")}
for l in open(d+"/in/upd.tsv"):
    i,w=l.rstrip("\n").split("\t"); pts[int(i)]=w
for i in dele: pts.pop(i,None)
P0={int(l.split("\t")[0]):sw.loads(l.split("\t")[1]) for l in open(d+"/in/pts.tsv")}
shapes={l.split("\t")[0]:sw.loads(l.split("\t")[1]) for l in open(d+"/in/shapes.tsv")}
P={i:sw.loads(w) for i,w in pts.items()}
pts0={int(l.split("\t")[0]):l.split("\t")[1].strip() for l in open(d+"/in/pts.tsv")}
def pr(fn,p,s):
    return {"within":p.within(s),"intersects":p.intersects(s),"disjoint":p.disjoint(s),"touches":p.touches(s),
            "overlaps":p.overlaps(s),"crosses":p.crosses(s),"equals":p.equals(s)}.get(fn)
def parse(x):
    if x.startswith("ERR"): return x
    x=x[1:-1]; return {int(v) for v in x.split(",") if v}
summ=collections.Counter();
for l in open(d+"/geo.txt"):
    if not l.startswith("Q\t"): continue
    _,ph,fn,sn,a,b=l.rstrip("\n").split("\t"); idx=parse(a[4:]); scn=parse(b[5:])
    if fn in("containsRev","dWithin3_5_45"):
        if ph=="load" and isinstance(idx,str): print("ERR",ph,fn,sn,idx)
        continue
    if isinstance(idx,str) or isinstance(scn,str):
        summ["err:"+sn]+=1; continue
    s=shapes[sn]
    exp={i for i,p in (P0 if ph=="load" else P).items() if pr(fn,p,s)}
    if idx!=scn:
        summ["idx!=scan"]+=1; print("IDX!=SCAN",ph,fn,sn,"idx-only",sorted(idx-scn)[:8],"scan-only",sorted(scn-idx)[:8])
    if exp is not None:
        ex=exp
        if scn!=ex:
            sym=scn^ex
            nb=[i for i in sym if not (P0 if ph=="load" else P)[i].touches(s)]
            if not nb: summ["boundary-only"]+=1; continue
            summ["scan!=oracle"]+=1
            print("SCAN!=ORACLE",ph,fn,sn,"nonboundary diffs",len(nb),"of which scan-only",len([i for i in nb if i in scn]),"oracle-only",len([i for i in nb if i in ex]),"e.g.",[(i,(pts0 if ph=='load' else pts)[i],i in scn) for i in sorted(nb)[:2]])
print(dict(summ))
