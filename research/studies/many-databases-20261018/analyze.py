# REMOVE WHEN: the many-databases findings are filed or dropped.
import json, re, numpy as np
def load(l): return [json.loads(x) for x in open(f"results-{l}.jsonl")]
def fit(rows, k):
    n=[r["n"] for r in rows]; y=[r[k] for r in rows]; s,i=np.polyfit(n,y,1); return s,i
def histo(f):
    d={}
    for l in open(f):
        m=re.match(r'\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)',l)
        if m:d[m.group(3)]=(int(m.group(1)),int(m.group(2)))
    return d
o=["REMOVE WHEN: the many-databases findings are filed or dropped.","",
"# Cost of open databases on an ArcadeDB server (discussion #1359)","",
"Server: eclipse-temurin:25-jdk, -Xmx1g, docker -m 2g, cpus 14-15. Each database: `create database dN`, one document type T, one record. All numbers below come from `analyze.py` over `results-*.jsonl` (written by `run.py`). Heap is used heap after `jcmd GC.run`.","",
"| version | N | heap MiB | threads | fds | RSS MiB | create ms/db | close ms | reopen ms |","|---|---|---|---|---|---|---|---|---|"]
for l,name in (("main","main ffc4de1c4c"),("v26102","26.10.2 e5040d0339")):
    R=load(l); g=[r for r in R if r.get("tag") in("baseline","grow")]
    for r in g: o.append(f"| {name} | {r['n']} | {r['heap_used']/2**20:.1f} | {r['threads']} | {r['fds']} | {r['rss']/2**20:.0f} | {r.get('create_s_per_db',0)*1000:.0f} | {r.get('close_s',0)*1000:.0f} | {r.get('reopen_s',0)*1000:.1f} |")
o+=["","## Linear fit per database (all points N=0..max)","","| version | heap bytes/db | threads/db | fds/db | RSS bytes/db |","|---|---|---|---|---|"]
for l,name in (("main","main"),("v26102","26.10.2")):
    g=[r for r in load(l) if r.get("tag") in("baseline","grow")]
    o.append(f"| {name} | {fit(g,'heap_used')[0]:.0f} | {fit(g,'threads')[0]:.3f} | {fit(g,'fds')[0]:.3f} | {fit(g,'rss')[0]:.0f} |")
R=load("main")
d=[r for r in R if r["tag"]=="dirsize"][0]["bytes"]; o+=["",f"Disk: {d/2000/1024:.0f} KiB per tiny database (main, N=2000).",""]
a=histo("histo-main-N100.txt"); b=histo("histo-main-N2000.txt")
o+=["## Class histogram diff, main, N=100 to N=2000 (live objects, top 10 by bytes)","","| class | +bytes | +instances |","|---|---|---|"]
for x in sorted(((b[k][1]-a.get(k,(0,0))[1],k,b[k][0]-a.get(k,(0,0))[0]) for k in b),reverse=True)[:10]: o.append(f"| {x[1]} | {x[0]} | {x[2]} |")
o+=["","## Thread names at N=100 (main, grouped, digits as #)","","```",open("threads-mainthr-N100.txt").read().rstrip(),"```","","## Restart with 2000 databases on disk (main)","","| step | seconds / value |","|---|---|"]
for r in R:
    if r["tag"]=="restart-ready": o.append(f"| server ready | {r['seconds']:.1f} s |")
    if r["tag"] in("after-restart-before-any-request","idle-t0","idle-t180"): o.append(f"| {r['tag']} | heap {r['heap_used']/2**20:.1f} MiB, threads {r['threads']}, fds {r['fds']}, RSS {r['rss']/2**20:.0f} MiB |")
s=[r for r in R if r["tag"]=="start-empty"][0]["seconds"]; o.append(f"| cold start, no databases | {s:.1f} s |")
open("SUMMARY.md","w").write("\n".join(o)+"\n")
