#!/usr/bin/env python3
"""score_mem.py OUTDIR: the untimed probes (OUTDIR/memprobe/REGIME/ARM.0.95.K.txt, 3 repeats per arm and regime): median and range per arm of heap after a forced GC (open / warm / end), process RSS, cgroup anon/file/peak, storage reads of
the timed pass, recall. No pairing, no verdict: these are resident-size measurements, not timings. stdlib."""
import os, re, statistics, sys
od = sys.argv[1]; K = ["open_heap_used_gc_mb", "warm_heap_used_gc_mb", "end_heap_used_gc_mb", "end_direct_used_mb", "warm_vmrss_mb", "end_vmrss_mb", "end_vmhwm_mb", "anon", "file", "peak", "oom_kill"]
for reg in ("IN", "OUT"):
    d = os.path.join(od, "memprobe", reg)
    if not os.path.isdir(d): continue
    arms = {}
    for fn in sorted(os.listdir(d)):
        m = re.match(r"^(\w+)\.0\.95\.(\d+)\.txt$", fn)
        if not m: continue
        r = {"info": {}, "res": {}}
        for l in open(os.path.join(d, fn), errors="replace"):
            if l.startswith("INFO "): r["info"].update(dict(re.findall(r"(\w+)=(\S+)", l)))
            elif l.startswith("RESULT "): p = l.split(); r["res"][p[1]] = float(p[2])
        if "recall_at_10" in r["res"]: arms.setdefault(m.group(1), []).append(r)
    print(f"== memory probes, regime {reg} (target 0.95 setting; each cell: median [min-max] over repeats; MiB)")
    cols = K + ["io_read_mb", "recall_at_10"]; W = 17
    short = {"open_heap_used_gc_mb": "heap_open", "warm_heap_used_gc_mb": "heap_warm", "end_heap_used_gc_mb": "heap_end", "end_direct_used_mb": "direct_end", "warm_vmrss_mb": "rss_warm", "end_vmrss_mb": "rss_end", "end_vmhwm_mb": "rss_peak",
             "anon": "cg_anon", "file": "cg_file", "peak": "cg_peak", "oom_kill": "oom", "io_read_mb": "io_read_mb", "recall_at_10": "recall@10"}
    print("arm".ljust(8) + "n".rjust(2) + "".join(short[c].rjust(W) for c in cols))
    for arm, rs in arms.items():
        cells = []
        for c in cols:
            v = [float(x["info"][c]) if c in x["info"] else x["res"].get(c) for x in rs]; v = [x for x in v if x is not None]
            cells.append(("%s[%s-%s]" % tuple(f"{x:.4g}" for x in (statistics.median(v), min(v), max(v)))) if v else "-")
        print(arm.ljust(8) + str(len(rs)).rjust(2) + "".join(c.rjust(W) for c in cells))
