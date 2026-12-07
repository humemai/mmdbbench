import json,glob,sys,collections
rows=[]
for f in sorted(glob.glob('out/in-b22b-*/summary.json')):
    d=json.load(open(f)); a=d['args']
    for c in d['cycles']:
        i=c.get('inject') or {}
        v1=c.get('v1',{})
        rows.append((a['workload'],a['flush'],i.get('kind'),'skipped' if i.get('skipped') else 'applied',i.get('documented_limit'),'BAD' if c.get('bad') else 'ok',v1.get('rc'),(v1.get('viol') or [''])[0][:90]))
cnt=collections.Counter((r[0],r[1],r[2],r[3],r[4],r[5],r[6]) for r in rows)
for k,v in sorted(cnt.items(), key=lambda x:str(x)): print(v,k)
