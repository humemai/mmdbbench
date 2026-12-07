#!/usr/bin/env python3
"""g1_parse.py LOG WALL_S: GC summary of a native-image G1 log (-XX:+PrintGC -XX:+VerboseGC), HotSpot-style lines such as
'[1.234s][info][gc] GC(3) Pause Young (Normal) (G1 Evacuation Pause) 123M->45M(512M) 5.678ms'. Copied bytes are not in the default G1 log: 'reclaimed' = sum(before-after).
Exits 1 (and shows the GC-looking lines) when nothing matches, so a chain can stop on an unparseable format."""
import re, sys
log, wall = sys.argv[1], float(sys.argv[2]); txt = open(log, errors="replace").read()
U = {"K": 1 / 1024, "M": 1.0, "G": 1024.0, "B": 1 / 1048576}
P = re.compile(r"GC\((\d+)\) Pause (Young|Full|Remark|Cleanup)[^\n]*? (\d+(?:\.\d+)?)([BKMG])->(\d+(?:\.\d+)?)([BKMG])\((\d+(?:\.\d+)?)([BKMG])\) (\d+(?:\.\d+)?)ms")
P2 = re.compile(r"GC\((\d+)\) Pause (Remark|Cleanup)[^\n]* (\d+(?:\.\d+)?)ms")
ev = []
for line in txt.splitlines():
    m = P.search(line)
    if m:
        g, kind, b, bu, a, au, tot, tu, ms = m.groups(); ev.append((kind, float(b) * U[bu], float(a) * U[au], float(tot) * U[tu], float(ms), "Mixed" in line)); continue
    m = P2.search(line)
    if m: ev.append((m.group(2), 0.0, 0.0, 0.0, float(m.group(3)), False))
if not ev:
    print("NO G1 PAUSE LINES MATCHED; GC-looking lines:")
    for l in [l for l in txt.splitlines() if "GC" in l][:15]: print(l[:200])
    sys.exit(1)
yo = [e for e in ev if e[0] == "Young"]; fu = [e for e in ev if e[0] == "Full"]; cc = [e for e in ev if e[0] in ("Remark", "Cleanup")]
ms = sum(e[4] for e in ev); rec = sum(max(0.0, e[1] - e[2]) for e in yo + fu)
print(f"young_gcs {len(yo)} (mixed {sum(1 for e in yo if e[5])})  full_gcs {len(fu)}  remark_cleanup_pauses {len(cc)}  pause_s {ms/1000:.1f}  gc_share_of_write_wall {100*ms/1000/wall:.1f}%  "
      f"reclaimed_GB {rec/1024:.2f} (copied bytes n/a in G1 log)  max_pause_ms {max(e[4] for e in ev):.0f}  heap_total_MB_last {ev[-1][3]:.0f}")
