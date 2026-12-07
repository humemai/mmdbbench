#!/usr/bin/env python3
# REMOVE WHEN: the jvector native-call-overhead PR (JVECTOR-PR-DRAFT.md) is opened, merged or dropped.
"""prof_share.py FILE.collapsed[.gz]...: self-frame share of the Java wrapper frames and the kernel, and the share of samples under VectorUtil.squareL2Distance. Untimed: shares of profiler samples, not times."""
import gzip, re, sys
PATS = {"MemorySegmentVectorFloat.length": r"MemorySegmentVectorFloat\.length$", "MemorySegmentVectorFloat.get": r"MemorySegmentVectorFloat\.get$",
        "downcall MH chain (LambdaForm$MH)": r"^java/lang/invoke/LambdaForm\$MH", "VarHandle read": r"VarHandle.*\.get$|VarHandleReferences",
        "heap segment unsafeGetBase/Offset": r"HeapMemorySegmentImpl.*unsafeGet(Base|Offset)", "AVX kernel (euclidean_f32)": r"euclidean_f32",
        "NativeSimdOps.euclidean_f32 (Java)": r"NativeSimdOps\.euclidean_f32$"}
for path in sys.argv[1:]:
    tot = 0; self_ = {k: 0 for k in PATS}; under = 0
    for line in (gzip.open(path, "rt") if path.endswith(".gz") else open(path)):
        line = line.rstrip("\n")
        if " " not in line: continue
        stack, n = line.rsplit(" ", 1); n = int(n); frames = stack.split(";"); tot += n; leaf = frames[-1]
        for k, rx in PATS.items():
            if re.search(rx, leaf): self_[k] += n
        if any(f.endswith("VectorUtil.squareL2Distance") for f in frames): under += n
    print(f"== {path}  samples={tot}")
    for k, v in self_.items(): print(f"  {k:40s} {100.0*v/tot:5.1f}%  ({v})")
    print(f"  {'under VectorUtil.squareL2Distance':40s} {100.0*under/tot:5.1f}%  ({under})")
