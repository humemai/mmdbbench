"""jfrinc.py SAMPLES.json SUBSTR... : inclusive share (all threads of the query) of every frame whose Type.method contains one of the substrings."""
import sys, json, collections
d=json.load(open(sys.argv[1])); subs=sys.argv[2:]
tot=0; inc=collections.Counter()
for e in d["recording"]["events"]:
    v=e["values"]; th=(v.get("sampledThread") or {}).get("javaName") or "?"
    fr=(v.get("stackTrace") or {}).get("frames") or []
    if not fr: continue
    tot+=1
    for n in set(f["method"]["type"]["name"].split('/')[-1]+"."+f["method"]["name"] for f in fr): inc[n]+=1
for k,v in inc.most_common():
    if any(s in k for s in subs): print(f"{100*v/tot:5.1f}% {k}")
print("total samples",tot)
