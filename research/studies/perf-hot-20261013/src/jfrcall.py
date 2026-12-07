"""jfrcall.py SAMPLES.json METHOD [depth] [THREAD_SUBSTR]: caller chains (with line numbers) above METHOD (as Type.name) for samples whose leaf or any frame is METHOD.
With --leaf only samples whose leaf frame is METHOD."""
import sys, json, collections
a=[x for x in sys.argv[1:] if not x.startswith('--')]
data=json.load(open(a[0])); m=a[1]; d=int(a[2]) if len(a)>2 else 3; want=a[3] if len(a)>3 else None
leaf='--leaf' in sys.argv
c=collections.Counter(); n=tot=0
for e in data["recording"]["events"]:
    v=e["values"]; th=(v.get("sampledThread") or {}).get("javaName") or "?"
    if want and want not in th: continue
    fr=(v.get("stackTrace") or {}).get("frames") or []
    if not fr: continue
    tot+=1
    names=[f["method"]["type"]["name"]+"."+f["method"]["name"] for f in fr]
    for i,nm in enumerate(names):
        if nm==m and (not leaf or i==0):
            n+=1
            c[" <- ".join(names[j].split('/')[-1]+":"+str(fr[j].get("lineNumber")) for j in range(i,min(len(fr),i+d+1)))]+=1
            break
print(f"{m}: {100*n/tot:.1f}% of {tot}")
for k,v in c.most_common(10): print(f"{100*v/tot:5.1f}% {k}")
