# REMOVE WHEN: the index build mode measurement is filed or dropped. Top frames of a jdk.ExecutionSample dump: python3 jfr_top.py <jfr print output>
import re, sys, collections
txt = open(sys.argv[1]).read()
self_c, incl = collections.Counter(), collections.Counter(); n = 0
for ev in txt.split("jdk.ExecutionSample")[1:]:
    frames = re.findall(r"^\s+([\w$.]+)\(", ev, re.M)
    if not frames: continue
    n += 1; self_c[frames[0]] += 1
    for f in set(frames): incl[f] += 1
print(f"samples {n}")
print("SELF"); [print(f"  {c*100/n:5.1f}% {f}") for f, c in self_c.most_common(14)]
print("INCLUSIVE (arcadedb)"); [print(f"  {c*100/n:5.1f}% {f}") for f, c in incl.most_common(60) if "arcadedb" in f][:24]
