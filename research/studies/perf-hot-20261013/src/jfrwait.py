"""jfrwait.py EVENTS.json: per thread, count and total duration (s) of jdk.FileForce, jdk.FileWrite, jdk.JavaMonitorEnter, jdk.JavaMonitorWait, jdk.ThreadPark, jdk.ThreadSleep.
Input: jfr print --json --events jdk.FileForce,jdk.FileWrite,jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark,jdk.ThreadSleep X.jfr"""
import sys, json, re, collections
def dur(s):
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?", s)
    h, mi, se = m.groups()
    return int(h or 0) * 3600 + int(mi or 0) * 60 + float(se or 0)
d = json.load(open(sys.argv[1]))
agg = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0.0]))
for e in d["recording"]["events"]:
    v = e["values"]
    th = (v.get("eventThread") or {}).get("javaName") or "?"
    t = e["type"]
    a = agg[th][t]
    a[0] += 1
    a[1] += dur(v["duration"])
for th, ev in sorted(agg.items(), key=lambda kv: -sum(x[1] for x in kv[1].values())):
    print(f"{th}:")
    for t, (n, s) in sorted(ev.items(), key=lambda kv: -kv[1][1]):
        print(f"   {t:28s} n={n:7d} total={s:9.3f}s")
