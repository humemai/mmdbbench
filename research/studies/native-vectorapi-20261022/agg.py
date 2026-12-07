#!/usr/bin/env python3
"""Aggregate the two untimed profiles. jvm.collapsed (async-profiler collapsed, itimer 5 ms) and native-gdb.txt (gdb 'thread apply all bt 10', one attach per sample).
Only stacks that contain addGraphNode / searchOneLayer (the graph build) count. Prints self (top frame) and inclusive shares."""
import re, sys, collections
def jvm(path):
    self_c, incl, n = collections.Counter(), collections.Counter(), 0
    for line in open(path):
        st, _, c = line.rpartition(" "); c = int(c); fr = st.split(";")
        if not any("addGraphNode" in f or "searchOneLayer" in f for f in fr): continue
        n += c; self_c[fr[-1]] += c
        for f in set(fr): incl[f] += c
    return n, self_c, incl
def nat(path):
    text = open(path, errors="replace").read(); self_c, incl, n = collections.Counter(), collections.Counter(), 0
    def name(l):
        m = re.match(r"#\d+\s+(?:0x[0-9a-f]+ in )?(.+?)(?: \(| at |$)", l); f = m.group(1).strip() if m else l.strip()
        return re.sub(r"_[A-Za-z0-9]{20,24}$", "", f)
    for t in re.split(r"\n(?=Thread \d+ )", text):
        ls = [l for l in t.splitlines() if l.startswith("#")]
        if not ls or not any(("addGraphNode" in l or "searchOneLayer" in l) for l in ls): continue
        n += 1; self_c[name(ls[0])] += 1
        for f in {name(l) for l in ls}: incl[f] += 1
    return n, self_c, incl
def show(title, n, s, i, top=18):
    print(f"## {title}: {n} samples in the graph build")
    print("self (top frame)"); [print(f"  {100*c/n:5.1f}%  {f}") for f, c in s.most_common(top)]
    print("inclusive (selected)")
    for k in ("addGraphNode", "searchOneLayer", "squareL2Distance", "VectorUtil", "PanamaVectorUtilSupport", "NativeVectorUtilSupport", "retainDiverse", "ConcurrentNeighborMap", "insertDiverse", "findConnected", "downcall", "Linker", "MemorySegment", "Safepoint", "GC", "Collect"):
        tot = sum(c for f, c in i.items() if k in f and True) if False else max([c for f, c in i.items() if k in f] or [0])
        if tot: print(f"  {100*tot/n:5.1f}%  *{k}*  (largest single frame matching)")
if __name__ == "__main__":
    show("JVM (JPype, PanamaVectorizationProvider, async-profiler)", *jvm(sys.argv[1]))
    show("native image (Highway FFM, gdb)", *nat(sys.argv[2]))
