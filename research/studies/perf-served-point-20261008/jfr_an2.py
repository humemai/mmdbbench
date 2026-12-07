import json,sys,collections
d=json.load(open(sys.argv[1])); ev=d['recording']['events']
def nm(f): m=f['method']; return m['type']['name']+'.'+m['name']
pats=sys.argv[2:]
tot=0; c=collections.Counter()
for e in ev:
    fr=e['values']['stackTrace']['frames']; names=[nm(f) for f in fr]
    if not any('AbstractServerHttpHandler.handleRequest' in n for n in names): continue
    tot+=1
    for p in pats:
        if any(p in n for n in names): c[p]+=1
print('handler samples',tot)
for p in pats: print('%5d %5.1f%%  %s'%(c[p],100*c[p]/tot,p))
