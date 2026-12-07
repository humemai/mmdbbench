import re,sys,collections
t=open(sys.argv[1]).read()
blocks=re.split(r'\n(?=VIOLATION)',t)
bylay=collections.Counter(); feat=collections.Counter(); samples={}
for b in blocks:
    m=re.match(r'VIOLATION oracle=(\S+) seed=(\d+) section=\S+ layout=(\S+) q=(\d+) kind=(\S+) mode=(\S+)\n  sql: (.*)\n  (.*)',b)
    if not m: continue
    if m.group(1)!='LAYOUT:p' and not m.group(1).startswith('TLP:union'): continue
    sql=m.group(7)
    bylay[m.group(3)]+=1
    feats=[]
    if 'SELECT' in sql[sql.index('FROM'):]: feats.append('subquery')
    if re.search(r' IN \[|IN \(|IN :|IN \?',sql): feats.append('IN')
    if '<=>' in sql: feats.append('<=>')
    if 'NOT IN' in sql: feats.append('NOT IN')
    key=(m.group(3),tuple(feats))
    feat[key]+=1
    samples.setdefault(key,[]).append((int(m.group(2)),int(m.group(4)),sql[:260]))
print(bylay)
for k,v in sorted(feat.items(), key=lambda x:-x[1])[:25]:
    s=min(samples[k], key=lambda x: len(x[2]))
    print(v,k,'\n     e.g. seed',s[0],'q',s[1],s[2])
