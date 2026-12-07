#!/usr/bin/env python3
"""Interleaved cold-start A/B: ab_cold.py ROUNDS CPUS name=PYTHON::JVMARGS ...  (median ms of import/start/db/total, min total)"""
import subprocess, sys, os, statistics as st
S=os.path.dirname(os.path.abspath(__file__))
rounds=int(sys.argv[1]); cpus=sys.argv[2]; vs=[]
for a in sys.argv[3:]:
    n,rest=a.split("=",1); py,args=rest.split("::",1); vs.append((n,py,args))
res={n:[] for n,_,_ in vs}
for r in range(rounds):
    for n,py,args in vs:
        env=dict(os.environ, ARCADEDB_JVM_ARGS=args)
        o=subprocess.run(["taskset","-c",cpus,py,S+"/cold.py"],env=env,capture_output=True,text=True)
        l=[x for x in o.stdout.splitlines() if x.startswith("PH")]
        if not l: print("FAIL",n,o.stderr[-400:]); continue
        res[n].append([float(x) for x in l[0].split()[1:]])
for n,_,_ in vs:
    c=list(zip(*res[n]))
    print(f"{n:28s} n={len(res[n])} imp/start/db/total med: "+" ".join("%5.0f"%st.median(x) for x in c)+f"  min total {min(c[3]):.0f}")
