#!/usr/bin/env python3
"""Top frames of the active (non-idle) thread per gdb sample, native images; and the async-profiler collapsed JVM profile. Untimed direction only."""
import re, sys, collections
def nat(path):
    c = collections.Counter(); n = 0
    for line in open(path, errors="replace"):
        if not line.startswith("#0"): continue
        m = re.match(r"#0\s+(?:0x[0-9a-f]+ in )?(.+?)(?: \(| at |$)", line); f = m.group(1).strip() if m else line
        if "syscall_cancel" in f or "futex_wait" in f: continue
        c[re.sub(r"_[A-Za-z0-9]{20,24}$", "", f)] += 1; n += 1
    return n, c
def jvm(path):
    c = collections.Counter(); n = 0
    for line in open(path):
        st, _, k = line.rpartition(" "); fr = st.split(";")
        if not any("addGraphNode" in f or "searchOneLayer" in f for f in fr): continue
        c[fr[-1].replace("/", ".")] += int(k); n += int(k)
    return n, c
for title, (n, c) in [("native image c, scalar DefaultVectorUtilSupport (gdb, 50k build)", nat("native-gdb.txt")),
                      ("native image img1 + Highway FFM provider forced (gdb, 50k build)", nat("hw-gdb.txt")),
                      ("JVM, PanamaVectorizationProvider (async-profiler itimer, 50k build)", jvm("jvm.collapsed"))]:
    print(f"## {title}: {n} samples")
    for f, k in c.most_common(9): print(f"  {100*k/n:5.1f}%  {f}")
