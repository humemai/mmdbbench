"""Aggregate jdk.ExecutionSample stacks from `jfr print --json --stack-depth 64 --events jdk.ExecutionSample`.

Prints, per thread group (the main thread, and any other thread with samples):
  top self frames (the leaf method), and top inclusive frames (any frame on the stack, counted once per sample),
with their share of that thread's samples. Usage: python jfr_hot.py samples.json [TOP] [THREAD_SUBSTR]
"""
import collections
import json
import sys

data = json.load(open(sys.argv[1]))
TOP = int(sys.argv[2]) if len(sys.argv) > 2 else 25
WANT = sys.argv[3] if len(sys.argv) > 3 else None
events = data["recording"]["events"]


def fname(fr):
    m = fr["method"]
    t = m["type"]["name"]
    return f"{t}.{m['name']}"


by_thread = collections.defaultdict(list)
for e in events:
    v = e["values"]
    th = (v.get("sampledThread") or {}).get("javaName") or "?"
    frames = (v.get("stackTrace") or {}).get("frames") or []
    by_thread[th].append([fname(f) for f in frames])

for th, stacks in sorted(by_thread.items(), key=lambda kv: -len(kv[1])):
    if WANT and WANT not in th:
        continue
    n = len(stacks)
    if n < 20:
        continue
    selfc = collections.Counter(s[0] for s in stacks if s)
    incl = collections.Counter()
    for s in stacks:
        for f in set(s):
            incl[f] += 1
    print(f"== thread {th}: {n} samples")
    print("  self:")
    for f, c in selfc.most_common(TOP):
        print(f"    {100 * c / n:5.1f}%  {f}")
    print("  inclusive:")
    for f, c in incl.most_common(TOP * 2):
        print(f"    {100 * c / n:5.1f}%  {f}")
