#!/usr/bin/env python3
"""gc_parse.py N|J LOG WALL_S: GC summary of a container log. N = native Serial (-XX:+PrintGC -XX:+VerboseGC): young count, copied = Survivor after + Old growth, young + full pause ms, eden (median / max of the 'Eden: before' size), GC share of WALL_S.
J = JVM image ZGC (-Xlog:gc): collection counts only (copy volume is not defined for a concurrent relocating collector)."""
import re, statistics as st, sys
arm, log, wall = sys.argv[1], sys.argv[2], float(sys.argv[3]); txt = open(log, errors="replace").read()
if arm == "N":
    P = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\) Pause (Incremental|Full) GC \(.+?\) (\d+\.\d+)M->(\d+\.\d+)M (\d+\.\d+)ms"); S = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\)   (Eden|Survivor|Old): (\d+\.\d+)M->(\d+\.\d+)M")
    sp = {}
    for m in S.finditer(txt): sp.setdefault(int(m.group(2)), {})[m.group(3)] = (float(m.group(4)), float(m.group(5)))
    y = []; full = []
    for m in P.finditer(txt):
        d = sp.get(int(m.group(2)), {})
        if m.group(3) == "Full": full.append(float(m.group(6)))
        elif len(d) == 3: y.append((float(m.group(6)), d["Eden"][0], d["Survivor"][1], d["Old"][0], d["Old"][1]))
    cp = [s + max(0, oa - ob) for _, _, s, ob, oa in y]; ms = sum(g[0] for g in y); fms = sum(full)
    print(f"young_gcs {len(y)}  full_gcs {len(full)}  copied_GB {sum(cp)/1024:.2f}  young_gc_s {ms/1000:.1f}  full_gc_s {fms/1000:.1f}  gc_share_of_write_wall {100*(ms+fms)/1000/wall:.1f}%  eden_MB median {st.median(g[1] for g in y):.0f} max {max(g[1] for g in y):.0f}" if y else "no young GC lines")
else:
    mi = re.findall(r"GC\((\d+)\) (Minor|Major) Collection \((.+?)\) (\S+)->(\S+) (\d+\.\d+)s", txt); mn = sum(1 for m in mi if m[1] == "Minor"); mj = sum(1 for m in mi if m[1] == "Major")
    print(f"zgc_minor {mn}  zgc_major {mj}  zgc_collection_s_concurrent {sum(float(m[5]) for m in mi):.1f}  (completed-collection lines {len(mi)})")
