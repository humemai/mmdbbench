# REMOVE WHEN: the q_high native-TIMESERIES scan cost is fixed upstream or filed and its issue closed.
import re,sys,collections
txt=sys.stdin.read()
ev=txt.split("jdk.ExecutionSample")[1:]
top=collections.Counter(); incl=collections.Counter(); n=0
for e in ev:
    fr=re.findall(r"^\s+([\w.$<>]+)\(.*line:",e,re.M)
    if not fr: continue
    n+=1; top[fr[0]]+=1
    for x in set(fr): incl[x]+=1
print("samples",n)
print("--top (self) frames")
for k,v in top.most_common(14): print(f"{100*v/n:5.1f}% {k}")
print("--inclusive (com.arcadedb)")
c=[(k,v) for k,v in incl.most_common(400) if k.startswith("com.arcadedb")]
for k,v in c[:18]: print(f"{100*v/n:5.1f}% {k}")
