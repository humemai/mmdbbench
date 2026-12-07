# REMOVE WHEN: the #10261 column-constraint probe is filed upstream and closed.
# REMOVE WHEN: the #10261 column-constraint probe is filed upstream and closed.
import sys,re,collections
f=sys.argv[1]; paths=["sqlset","sqlparam","sqlvalues","sqlcontent","httpsql","gateway","lineproto"]
d=collections.OrderedDict()
for l in open(f):
    if not l.startswith("CELL "): continue
    s,p,c,o,rb=(l[5:].rstrip("\n").split("|")+["","","","",""])[:5]
    if c=="<alter>":
        d.setdefault(s,collections.OrderedDict()).setdefault("_alter",{})[p]=o; continue
    d.setdefault(s,collections.OrderedDict()).setdefault(c,{})[p]=(o,rb)
def short(t):
    if t is None: return "-"
    o,rb=t
    if o.startswith("OK"): return "ok:"+(rb if rb else "")
    if o.startswith("REFUSED"): m=re.match(r"REFUSED (\w+)",o); return "REF:"+m.group(1)[:12]+("*V" if "refuses" in o else "")
    if o.startswith("DROPPED"): return "DROP"
    if o.startswith("HTTP-REFUSED"): return "HTTP"+o.split()[1]
    if o.startswith("NA"): return "n/a"
    return o[:15]
for s,cs in d.items():
    al=cs.get("_alter",{}); print("==",s,"alter:",set(al.values()))
    for c,r in cs.items():
        if c=="_alter": continue
        print("  %-28s"%c[:28]," ".join("%s=%s"%(p[:5],short(r.get(p))) for p in paths))
