# REMOVE WHEN: the #10261 column-constraint probe is filed upstream and closed.
# REMOVE WHEN: the #10261 column-constraint probe is filed upstream and closed.
import sys,collections
def load(f):
    d=collections.OrderedDict()
    for l in open(f):
        if not l.startswith("CELL "): continue
        p=(l[5:].rstrip("\n").split("|")+[""]*5)[:5]
        s,pa,c,o,rb=p
        if c=="<alter>": continue
        d[(s,c,pa)]=("ACC" if o.startswith("OK") else "NA" if o.startswith("NA") else "REF", rb)
    return d
d=load(sys.argv[1])
cases=collections.OrderedDict()
for (s,c,pa),v in d.items(): cases.setdefault((s,c),{})[pa]=v
for (s,c),r in cases.items():
    acc={p for p,v in r.items() if v[0]=="ACC"}; ref={p for p,v in r.items() if v[0]=="REF"}
    rbs={v[1] for p,v in r.items() if v[0]=="ACC"}
    if (acc and ref) or len(rbs)>1:
        print(s,c,"ACC:",sorted(acc),"REF:",sorted(ref),"RB:",sorted(rbs) if len(rbs)>1 else "")
