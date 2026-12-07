import json,sys,collections
d=json.load(open(sys.argv[1]))
ev=d['recording']['events']
print(len(ev))
thr=collections.Counter(); top=collections.Counter(); incl=collections.Counter()
def nm(f):
    m=f['method']; return m['type']['name']+'.'+m['name']
for e in ev:
    v=e['values']; t=v['sampledThread']['javaName']
    thr[t]+=1
    fr=v['stackTrace']['frames']
    if not any('Handler' in nm(f) or 'undertow' in nm(f).lower() or 'arcadedb' in nm(f) for f in fr): continue
    top[(t.split('-')[0] if t else t, nm(fr[0]))]+=1
    seen=set()
    for f in fr:
        n=nm(f)
        if n not in seen: incl[n]+=1; seen.add(n)
print(thr.most_common(8))
tot=sum(c for (t,n),c in top.items())
print('arcade-ish samples',tot)
for k,c in top.most_common(25): print(c,k)
print('--- inclusive')
for n,c in incl.most_common(70): print(c,n)
