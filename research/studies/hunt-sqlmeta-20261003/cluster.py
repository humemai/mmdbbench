import re,sys,collections
t=open(sys.argv[1]).read()
blocks=re.split(r'\n(?=VIOLATION)',t)
per=collections.OrderedDict()
for b in blocks:
    m=re.match(r'VIOLATION oracle=(\S+) seed=(\d+) section=\S+ layout=(\S+) q=(\d+) kind=(\S+) mode=(\S+)\n  sql: (.*)\n  (.*)',b)
    if not m: continue
    per.setdefault(int(m.group(2)),[]).append(m)
for seed,ms in per.items():
    print("seed",seed,"viols",len(ms))
    seen=set()
    for m in ms:
        k=(m.group(1),m.group(4))
        if k in seen: continue
        seen.add(k)
        print("   ",m.group(1),m.group(3),"q"+m.group(4),m.group(5),m.group(6),"|",m.group(7)[:230])
