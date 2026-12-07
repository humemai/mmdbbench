#!/usr/bin/env python3
"""Aggregate hw2-*-gdb.txt (prof-hw2.sh): top frame of the active (non-idle) thread per gdb sample, grouped kernel / wrapper / other. Untimed, direction only."""
import re, sys, collections, os
runs = [("a-default", "scalar control (image a, provider default)"), ("a-native", "image a, jvector 4.0.2 as released, Highway"), ("b-native", "image b, jvector 4.0.2 + #771 patch, Highway"),
        ("fx-i-default", "fx-i scalar control (Vector API on, v3, force-inline fromVectorFloat)"), ("fx-i-panama", "fx-i Panama (Vector API on, x86-64-v3, PriorityForceInline fromVectorFloat)"),
        ("fx-c-default", "fx-c scalar control (compatibility)"), ("fx-c-panama", "fx-c Panama (Vector API on, compatibility, PriorityForceInline fromVectorFloat)"),
        ("fx-s-default", "fx-s (Vector API off, no Highway entry, compatibility, scalar path force-inlined), provider default")]
KERNEL = re.compile(r"euclidean_f32|AVX2|AVX3|SSE|hwy|N_[A-Z0-9]+::|SquaredL2|squared_l2", re.I)
WRAP = re.compile(r"MemorySegment|FfmKernels|NativeVectorUtilSupport|NativeSimdOps|HeapMemorySegment|VarHandle|Linker|DirectMethodHandle|MethodHandle|Invoker|downcall|ScopedMemoryAccess|Unsafe", re.I)
VAPI = re.compile(r"VectorSupport|FloatVector|fromVectorFloat|jdk_incubator_vector", re.I)
LEN = re.compile(r"ArrayVectorFloat_length|MemorySegmentVectorFloat_length")
DIST = re.compile(r"squareDistance|squareL2|ArrayVectorFloat_length|euclidean", re.I)
for tag, title in runs:
    g, p, rl = f"hw2-{tag}-gdb.txt", f"hw2-{tag}-provider.txt", f"hw2-{tag}-run.log"
    if not os.path.exists(g): print(f"## {title}: no data"); continue
    c = collections.Counter(); n = 0; grp = collections.Counter(); ln = 0
    for line in open(g, errors="replace"):
        if not line.startswith("#0"): continue
        m = re.match(r"#0\s+(?:0x[0-9a-f]+ in )?(.+?)(?: \(| at |$)", line); f = m.group(1).strip() if m else line
        if "syscall_cancel" in f or "futex_wait" in f: continue
        f = re.sub(r"_[A-Za-z0-9]{20,24}$", "", f); c[f] += 1; n += 1; ln += bool(LEN.search(f))
        grp["kernel" if KERNEL.search(f) else "vector-api-fallback" if VAPI.search(f) else "wrapper" if WRAP.search(f) else "other"] += 1
    prov = " | ".join(l.strip().split("] ", 1)[-1] for l in open(p, errors="replace")) if os.path.exists(p) else "(no provider file)"
    bs = ""
    if os.path.exists(rl):
        import re as _re
        m = _re.search(r"BUILD_S=([0-9.]+)", open(rl, errors="replace").read()); bs = f"BUILD_S={m.group(1)} (gdb-inflated, not a timing)" if m else "BUILD_S=?"
    print(f"## {title}: {n} samples; {bs}; length() frames {100*ln/max(n,1):.1f}%\n  {prov}")
    print("  groups: " + ", ".join(f"{k} {100*v/max(n,1):.1f}%" for k, v in grp.most_common()))
    for f, k in c.most_common(10): print(f"  {100*k/max(n,1):5.1f}%  {f}")
