#!/usr/bin/env python3
"""REMOVE WHEN: the native-maxheap50-ab-laptop study is finished. summarize.py [LOGDIR]: one row per container log: arm, case, limit, outcome (CLEAN | JAVA-OOM (catchable, exit 3, the process was alive) | KILLED (kernel OOM-kill) | OTHER), max heap, peak RSS / cgroup peak."""
import glob, os, re, sys
d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "log")
rows = []
for f in sorted(glob.glob(d + "/*.log")):
    arm, case = os.path.basename(f)[:-4].split(".", 1); t = open(f, errors="replace").read()
    m = re.search(r"container=\S+ arm=\S+ mem=(\S+) exit=(\d+) oomkilled=(\w+)", t)
    if not m: continue
    mem, rc, killed = m.group(1), int(m.group(2)), m.group(3) == "true"
    hm = re.findall(r"heap_max_mb=(\d+)", t); peak = [int(x) for x in re.findall(r"rss_peak=(\d+)", t)]; cg = [int(x) for x in re.findall(r"cg_peak=(\d+)", t)]
    ends = len(re.findall(r":end ", t)); exc = re.findall(r"EXCEPTION type=(\S+) msg=(.{0,110})", t)
    if killed: out = "KILLED (kernel OOM-kill, exit %d)" % rc
    elif exc: out = "JAVA-OOM catchable: " + exc[0][1].strip()[:80]
    elif rc == 0 and (ends or case.startswith("p1-")): out = "CLEAN"
    else: out = "OTHER exit %d" % rc
    if "p3-two" in case: out += " [%d of 2 processes ended]" % ends
    if "conc_done" in t: out += " " + re.search(r"conc_done (ins=\d+ qry=\d+ retry=\d+ err=\d+)", t).group(1)
    rows.append((case, arm, mem, out, hm[0] if hm else "-", max(peak) if peak else "-", max(cg) if cg else "-"))
print("| case | arm | limit | outcome | max heap MB | peak RSS MB | cgroup peak MB |\n|---|---|---|---|---|---|---|")
for r in sorted(rows): print("| " + " | ".join(str(x) for x in r) + " |")
