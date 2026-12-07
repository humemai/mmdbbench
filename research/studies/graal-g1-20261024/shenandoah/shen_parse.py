#!/usr/bin/env python3
"""shen_parse.py LOG WALL_S: GC summary of a native-image Shenandoah log (-XX:+PrintGC -XX:+VerboseGC). HotSpot unified-logging lines of the labs port, e.g.
'[1.234s][info][gc          ] GC(3) Pause Init Mark 0.045ms'   (stop-the-world, no heap fields)
'[1.240s][info][gc          ] GC(3) Concurrent marking 5.612ms'  (concurrent phase)
'[1.300s][info][gc          ] GC(3) Concurrent cleanup 512M->420M(602M) 0.350ms'  (concurrent, with heap usage)
'[2.000s][info][gc          ] GC(7) Pause Degenerated GC (Mark) 600M->300M(602M) 40.100ms'  and  'GC(9) Pause Full 600M->200M(602M) 80.000ms'.
A pause or phase is counted ONLY from its end line (the one that carries the duration in ms). VerboseGC also prints a start line '[gc,start] GC(3) Pause Init Mark'
without a duration; it never matches (the G1 probe once double counted pauses from start lines).
Confirmed from source (simonis/labs-openjdk d3b9008124, share/gc/shenandoah/): titles of every pause and phase (shenandoahConcurrentGC.cpp event messages and
static msg strings, shenandoahDegeneratedGC.cpp 'Pause Degenerated GC (<point>)', shenandoahFullGC.cpp 'Pause Full'), heap usage on conc_cleanup/degen/full only
(log_heap_usage=true), 'Cancelling GC: <cause>' under tags gc,thread (shenandoahHeap.cpp), 'Heap Max Capacity: <n><unit>' and 'Mode:'/'Heuristics:' under gc,init
(gcInitLogger.cpp, shenandoahInitLogger.cpp). Generational mode adds ' (Young)'/' (Global)'/' (Old)' after the title, 'unload classes' variants add ' (unload classes)'.
Assumed (no real log yet): the exact tag padding, that heap usage prints as 'B->A(T)' like the real G1 SVM log of this study, and whether a 'Using Shenandoah' line
exists (the Shenandoah sources show none; is_shenandoah() falls back to the Heuristics line or a Pause Init Mark line). build_inner.sh runs this file on the real
smoke log (out/smoke-shen-run.log) and stops the build when it does not parse.
Mirrors ../g1_parse.py: STW pause sum, max pause, counts, and (instead of G1's single 'Concurrent Mark Cycle' line, which Shenandoah does not log) the concurrent
time per GC id: sum of the 'Concurrent ...' phase durations of that id. The STW pause sum is the number that compares with Serial/G1 pauses; the concurrent sum is
work done beside the application threads. A cycle = one 'Pause Init Mark' end line; degenerated and full GCs are counted separately.
Importable: parse(text, wall_s) -> dict. As a script it exits 1 (and shows GC-looking lines) when nothing matches; `--selftest` checks a synthetic sample."""
import re, sys

U = {"B": 1 / 1048576, "K": 1 / 1024, "M": 1.0, "G": 1024.0}
HEAP = r"(?: (\d+(?:\.\d+)?)([BKMG])->(\d+(?:\.\d+)?)([BKMG])\((\d+(?:\.\d+)?)([BKMG])\))?"
# tag field is padded inside the brackets ('[gc       ]'), so match any tag set that starts with gc
EV = re.compile(r"\[info\]\[gc[^\]]*\] GC\((\d+)\) (Pause|Concurrent) (.*?)" + HEAP + r" (\d+(?:\.\d+)?)ms\s*$")
CANCEL = re.compile(r"\[info\]\[gc[^\]]*\] (?:GC\(\d+\) )?Cancelling GC: (.+?)\s*$", re.M)  # unified logging adds the 'GC(n) ' prefix while a GC id is set
USING = re.compile(r"\[info\]\[gc[^\]]*\] Using Shenandoah\b")
MAXCAP = re.compile(r"Heap Max Capacity: (\d+(?:\.\d+)?)([KMGT]?)")


def is_shenandoah(text):
    """The init line of this port: 'Using Shenandoah' (universe.cpp prints Using <heap name>, as 'Using G1' in the G1 log); fallbacks for a log that lost it."""
    return bool(USING.search(text) or re.search(r"\[gc,init[^\]]*\] Heuristics: ", text) or re.search(r"GC\(\d+\) Pause Init Mark", text))


def parse(text, wall):
    ev = []  # (gc_id, kind, name, before_mb, after_mb, total_mb, ms)
    for line in text.splitlines():
        m = EV.search(line)
        if not m:
            continue
        gid, kind, name, b, bu, a, au, t, tu, ms = m.groups()
        ev.append((int(gid), kind, name, float(b) * U[bu] if b else None, float(a) * U[au] if a else None, float(t) * U[tu] if t else None, float(ms)))
    if not ev:
        return None
    pauses = [e for e in ev if e[1] == "Pause"]; conc = [e for e in ev if e[1] == "Concurrent"]
    init_mark = [e for e in pauses if e[2].startswith("Init Mark")]
    degen = [e for e in pauses if e[2].startswith("Degenerated GC")]; full = [e for e in pauses if e[2].startswith("Full")]
    per_id = {}
    for e in conc: per_id[e[0]] = per_id.get(e[0], 0.0) + e[6]
    conc_ids = sorted(per_id); conc_ms = [per_id[i] for i in conc_ids]
    p_ms = sum(e[6] for e in pauses); rec = sum(max(0.0, e[3] - e[4]) for e in ev if e[3] is not None and e[4] is not None)
    heap_last = [e[5] for e in ev if e[5] is not None]
    cap = MAXCAP.search(text); cap_mb = float(cap.group(1)) * {"": 1 / 1048576, "K": 1 / 1024, "M": 1.0, "G": 1024.0, "T": 1048576.0}[cap.group(2)] if cap else None
    return {
        "cycles": len(init_mark), "degenerated": len(degen), "full": len(full), "pauses": len(pauses), "cancelled": len(CANCEL.findall(text)),
        "pause_list": [e[6] for e in pauses], "pause_s": p_ms / 1000, "max_pause_ms": max((e[6] for e in pauses), default=0.0), "share": 100 * p_ms / 1000 / wall if wall else 0.0,
        "conc_cycles": len(conc_ids), "conc_s": sum(conc_ms) / 1000, "conc_max_ms": max(conc_ms, default=0.0),
        "reclaimed_gb": rec / 1024, "heap_total_mb_last": heap_last[-1] if heap_last else None, "heap_max_mb": cap_mb,
    }


SAMPLE = """[0.000s][info][gc,init] CPUs: 16 total, 2 available
[0.002s][info][gc,init] Heap Min Capacity: 600M
[0.002s][info][gc,init] Heap Max Capacity: 1618M
[0.002s][info][gc,init] Heap Region Size: 1M
[0.002s][info][gc,init] Mode: Snapshot-At-The-Beginning (SATB)
[0.002s][info][gc,init] Heuristics: Adaptive
[1.000s][info][gc,start    ] GC(0) Pause Init Mark
[1.001s][info][gc          ] GC(0) Pause Init Mark 0.500ms
[1.001s][info][gc,task     ] GC(0) Using 1 of 1 workers for concurrent marking
[1.002s][info][gc,start    ] GC(0) Concurrent marking roots
[1.002s][info][gc          ] GC(0) Concurrent marking roots 0.400ms
[1.010s][info][gc          ] GC(0) Concurrent marking 8.000ms
[1.011s][info][gc,start    ] GC(0) Pause Final Mark
[1.011s][info][gc          ] GC(0) Pause Final Mark 1.500ms
[1.012s][info][gc          ] GC(0) Concurrent thread roots 0.100ms
[1.012s][info][gc          ] GC(0) Concurrent weak references 0.050ms
[1.012s][info][gc          ] GC(0) Concurrent weak roots 0.050ms
[1.013s][info][gc          ] GC(0) Concurrent cleanup 500M->400M(600M) 0.250ms
[1.013s][info][gc,ergo     ] Pacer for Evacuation. Used CSet: 90M, Free: 100M, Non-Taxable: 10M, Alloc Tax Rate: 1.2x
[1.030s][info][gc          ] GC(0) Concurrent evacuation 18.000ms
[1.031s][info][gc,start    ] GC(0) Pause Init Update Refs
[1.031s][info][gc          ] GC(0) Pause Init Update Refs 0.100ms
[1.040s][info][gc          ] GC(0) Concurrent update references 9.000ms
[1.041s][info][gc          ] GC(0) Concurrent update thread roots 0.200ms
[1.041s][info][gc,start    ] GC(0) Pause Final Update Refs
[1.041s][info][gc          ] GC(0) Pause Final Update Refs 0.200ms
[1.042s][info][gc          ] GC(0) Concurrent cleanup 400M->200M(600M) 0.250ms
[2.000s][info][gc,thread   ] Cancelling GC: Allocation Failure
[2.001s][info][gc,start    ] GC(1) Pause Degenerated GC (Mark)
[2.050s][info][gc          ] GC(1) Pause Degenerated GC (Mark) 590M->300M(600M) 40.000ms
[2.060s][info][gc,start    ] GC(2) Pause Init Mark (unload classes)
[2.061s][info][gc          ] GC(2) Pause Init Mark (unload classes) 0.700ms
[2.070s][info][gc          ] GC(2) Concurrent marking (unload classes) 4.000ms
[3.000s][info][gc,start    ] GC(3) Pause Full
[3.000s][info][gc          ] GC(3) Pause Full 600M->100M(600M) 80.000ms
"""


def selftest():
    r = parse(SAMPLE, 10.0)
    # 7 pauses: 4 of cycle 0, degenerated, init mark (unload classes) of cycle 2, full. Start lines (gc,start) must NOT add pauses.
    want = {"cycles": 2, "degenerated": 1, "full": 1, "pauses": 7, "cancelled": 1, "conc_cycles": 2}
    for k, v in want.items(): assert r[k] == v, (k, r[k], v)
    assert abs(r["pause_s"] - (0.5 + 1.5 + 0.1 + 0.2 + 40 + 0.7 + 80) / 1000) < 1e-9, r["pause_s"]
    assert r["max_pause_ms"] == 80.0 and r["heap_max_mb"] == 1618.0
    assert abs(r["conc_s"] - (0.4 + 8 + 0.1 + 0.05 + 0.05 + 0.25 + 18 + 9 + 0.2 + 0.25 + 4) / 1000) < 1e-9, r["conc_s"]
    assert abs(r["reclaimed_gb"] - (100 + 200 + 290 + 500) / 1024) < 1e-9, r["reclaimed_gb"]
    assert is_shenandoah(SAMPLE) and not is_shenandoah("[0.000s][info][gc] Using G1\n")
    assert parse("[0.1s][info][gc,start] GC(0) Pause Init Mark\n", 1.0) is None   # a start line alone is no event
    print("shen_parse selftest ok (synthetic sample in the HotSpot format, NOT a real log)")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest": selftest(); sys.exit(0)
    log, wall = sys.argv[1], float(sys.argv[2]); txt = open(log, errors="replace").read(); r = parse(txt, wall)
    if r is None:
        print("NO SHENANDOAH PAUSE/CONCURRENT LINES MATCHED; GC-looking lines:")
        for l in [l for l in txt.splitlines() if "GC" in l][:15]: print(l[:200])
        sys.exit(1)
    print(f"cycles {r['cycles']}  degenerated_gcs {r['degenerated']}  full_gcs {r['full']}  cancelled_gcs {r['cancelled']}  stw_pauses {r['pauses']}  pause_s {r['pause_s']:.1f}  "
          f"gc_share_of_write_wall {r['share']:.1f}%  max_pause_ms {r['max_pause_ms']:.0f}  concurrent_cycles {r['conc_cycles']}  concurrent_s {r['conc_s']:.1f}  "
          f"max_concurrent_cycle_ms {r['conc_max_ms']:.0f}  reclaimed_GB {r['reclaimed_gb']:.2f} (sum of before-after on lines with heap usage)  heap_total_MB_last {r['heap_total_mb_last'] or 0:.0f}")
