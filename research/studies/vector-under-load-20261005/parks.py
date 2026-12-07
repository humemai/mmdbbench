#!/usr/bin/env python3
"""parks.py RUN_OUTPUT_TXT JFR_FILE

Reads the jdk.ThreadPark and jdk.JavaMonitorEnter events (threshold 1 ms) of one CompactionUnderLoad run, classifies
each wait by the lock its stack waits on, and prints, per episode, the longest and the summed wait of the reader and
writer threads on each lock class, with the start of the wait relative to the compaction start.

Classes (first matching frame wins, scanning from the top of the stack):
  index-rwlock   RWLockContext (the LSM index read/write lock that splitIndex takes for the page copy)
  file-lock      LockManager.tryLock (the per-file commit lock that commits and splitIndex take)
  sparse-mutator PaginatedSparseVectorEngine waiting on a ReentrantLock (mutatorLock: flush, compaction, refresh)
  sparse-own-parallel-scoring  a query waiting for its own scoring partitions (parallelTopK), not a lock
  rwlock-read@X / rwlock-write@X   a ReentrantReadWriteLock (the vector index's own lock) asked for by engine frame X
  mutex@X        a ReentrantLock (the vector index's graphBuildLock) asked for by engine frame X
  other          anything else (named by its top engine frame)
(2026-10-05 copy for vector-under-load-20261005; the original stays in compaction-20261004.)

The jfr tool runs in eclipse-temurin:25-jdk on cores 12-15 (reading-only work).
"""
import json, os, re, subprocess, sys
from datetime import datetime, timezone

out_txt, jfr = sys.argv[1], os.path.abspath(sys.argv[2])
d = os.path.dirname(jfr)
cmd = ["docker", "run", "--rm", "--cpuset-cpus", "12-15", "-m", "3g", "--user", f"{os.getuid()}:{os.getgid()}",
       "-v", f"{d}:/j:ro", "eclipse-temurin:25-jdk", "jfr", "print", "--json", "--stack-depth", "64",
       "--events", "jdk.ThreadPark,jdk.JavaMonitorEnter,jdk.FileForce,jdk.FileWrite", "/j/" + os.path.basename(jfr)]
raw = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
events = json.loads(raw)["recording"]["events"]

def ts(s):
    s = s.replace("Z", "+00:00")
    m = re.match(r"(.*\.\d{6})\d*(\+.*)", s)
    if m:
        s = m.group(1) + m.group(2)
    return datetime.fromisoformat(s).timestamp() * 1000.0

def dur_ms(v):
    if isinstance(v, (int, float)):
        return v / 1e6
    m = re.match(r"PT(?:(\d+)M)?([\d.]+)S", v)
    return (int(m.group(1) or 0) * 60 + float(m.group(2))) * 1000.0

def classify(frames):
    names = []
    for f in frames:
        meth = f.get("method", {})
        cls = meth.get("type", {}).get("name", "")
        names.append(cls + "." + meth.get("name", ""))
    if len(names) > 2 and "parkNanos" in names[1] and "CompactionUnderLoad" in names[2]:
        return "harness-pacing(descheduled)", names
    for n in names:
        if "RWLockContext" in n:
            return "index-rwlock", names
        if "LockManager.tryLock" in n:
            return "file-lock", names
        if "PaginatedSparseVectorEngine.parallelTopK" in n:
            return "sparse-own-parallel-scoring", names
        if "PaginatedSparseVectorEngine" in n and any("ReentrantLock" in x for x in names):
            return "sparse-mutator", names
    # vector index (2026-10-05 copy): the index's own ReentrantReadWriteLock, its graphBuildLock (a ReentrantLock),
    # named by the first engine frame that asked for it
    first = next((i for i, n in enumerate(names) if "com.arcadedb" in n or "com/arcadedb" in n), None)
    if first is not None:
        above = names[:first]
        where = names[first].split(".")[-2] + "." + names[first].split(".")[-1]
        if any("ReentrantReadWriteLock" in x for x in above):
            kind = "read" if any("ReadLock" in x for x in above) else "write" if any("WriteLock" in x for x in above) else "?"
            return f"rwlock-{kind}@{where}", names
        if any("ReentrantLock" in x for x in above):
            return f"mutex@{where}", names
    for n in names:
        if "com.arcadedb" in n or "com/arcadedb" in n:
            return "other:" + n.split(".")[-2] + "." + n.split(".")[-1], names
    return "other:" + (names[0] if names else "?"), names

waits = []
for e in events:
    v = e["values"]
    th = (v.get("eventThread") or {}).get("javaName", "?")
    frames = (v.get("stackTrace") or {}).get("frames", [])
    c, names = classify(frames)
    waits.append((ts(v["startTime"]), dur_ms(v["duration"]), th, c, names, e["type"]))

# episodes from the run output: compaction epoch windows; ctl episodes get their window from the relative stamps
eps = []
text = open(out_txt).read()
for m in re.finditer(r"EPISODE (\d+) (\S+)\s+\(\+([\d.]+) s \.\. \+([\d.]+) s\)\n(?:\s+compaction ([\d.]+) ms \(epoch ms (\d+) \.\. (\d+)\))?", text):
    eps.append(dict(i=int(m.group(1)), name=m.group(2), rel0=float(m.group(3)), rel1=float(m.group(4)),
                    cs=int(m.group(6)) if m.group(6) else None, ce=int(m.group(7)) if m.group(7) else None))
# map relative seconds to epoch with the first compaction episode
anchor = next((e for e in eps if e["cs"] is not None), None)
if anchor is None:
    sys.exit("no compaction episode found")
# the compaction starts 6 s after its episode start (Thread.sleep(6000)), plus indexState(): good to ~ms
off = anchor["cs"] - (anchor["rel0"] + 6.0) * 1000.0
for e in eps:
    e["t0"] = e["rel0"] * 1000.0 + off
    e["t1"] = e["rel1"] * 1000.0 + off

print(f"{len(waits)} park/monitor waits >= 1 ms in {os.path.basename(jfr)}")
for e in eps:
    sel = [w for w in waits if e["t0"] <= w[0] < e["t1"] and w[2] in ("reader", "writer")]
    hdr = f"EPISODE {e['i']} {e['name']}"
    if e["cs"]:
        hdr += f" (compaction {e['ce'] - e['cs']} ms)"
    print(hdr)
    groups = {}
    for w in sel:
        groups.setdefault((w[2], w[3]), []).append(w)
    if not groups:
        print("    no reader/writer waits >= 1 ms")
    for (th, c), ws in sorted(groups.items()):
        mx = max(ws, key=lambda w: w[1])
        rel = f"{mx[0] - e['cs']:+.0f} ms from compaction start" if e["cs"] else ""
        inwin = ""
        if e["cs"]:
            dur_in = [w for w in ws if w[0] + w[1] > e["cs"] and w[0] < e["ce"]]
            inwin = f", {len(dur_in)} overlap the compaction (sum {sum(w[1] for w in dur_in):.1f} ms)"
        print(f"    {th:6s} {c:28s} n={len(ws):4d} sum={sum(w[1] for w in ws):8.1f} ms max={mx[1]:7.1f} ms {rel}{inwin}")
    if os.environ.get("STACKS"):
        for (th, c), ws in sorted(groups.items()):
            mx = max(ws, key=lambda w: w[1])
            print(f"      stack of the longest {th} {c}: " + " < ".join(n.split('.')[-2] + '.' + n.split('.')[-1] for n in mx[4][:14]))
# file writes and forces of the compacting thread in the last 300 ms of each compaction (where splitIndex runs)
for e in eps:
    if not e["cs"]:
        continue
    fe = [w for w in waits if w[5] in ("jdk.FileForce", "jdk.FileWrite") and w[2] == "main" and e["ce"] - 300 <= w[0] <= e["ce"] + 5]
    for w in fe:
        top = [n for n in w[4] if "com/arcadedb" in n][:4]
        print(f"  EPISODE {e['i']} main {w[5]} {w[1]:.1f} ms at {w[0] - e['ce']:+.0f} ms from compaction end: " + " < ".join(x.split('.')[-2] + '.' + x.split('.')[-1] for x in top))
# the compaction thread is "main": its own waits show where splitIndex waited for the file lock
for e in eps:
    if not e["cs"]:
        continue
    sel = [w for w in waits if e["cs"] - 1 <= w[0] < e["ce"] + 1 and w[2] == "main"]
    for w in sorted(sel, key=lambda w: -w[1])[:3]:
        print(f"  EPISODE {e['i']} main (compacting) waited {w[1]:.1f} ms on {w[3]} at {w[0] - e['cs']:+.0f} ms")
