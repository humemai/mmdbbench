import sys, re, collections
blk=None; rows=[]
def flush():
    if blk is None: return
    g=collections.OrderedDict()
    for k,v in rows: g.setdefault(v,[]).append(k.strip())
    print(blk)
    for v,ks in g.items(): print("   ", ",".join(ks), "=>", v[:int(sys.argv[2]) if len(sys.argv)>2 else 220])
for line in open(sys.argv[1]):
    line=line.rstrip("\n")
    if line.startswith("==="):
        flush(); blk=line; rows=[]
    elif line.startswith("  ") and " : " in line and blk:
        k,v=line.split(" : ",1); rows.append((k,v))
    else:
        flush(); blk=None; rows=[]; print(line)
flush()
