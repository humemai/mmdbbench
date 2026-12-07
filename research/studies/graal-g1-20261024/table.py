#!/usr/bin/env python3
"""table.py [OUT_DIR] [RUNS]: the Serial vs G1 table of oracle/graal#12237, computed from out/*.out and out/*.log (no hand-typed number).
RUNS = comma list of LABEL:RUN pairs, default the four runs of 2026-10-25 (S-serial.r1, G-g1.r1 = run 1; S-serial, G-g1 = run 2).
Columns: write wall (client clock, whole write phase), stop-the-world pause sum and its share of write wall, max pause, collection counts,
G1 concurrent mark cycles (count, summed duration, how many were started by a humongous allocation), RSS high-water (VmHWM), cgroup memory.peak,
Runtime.maxMemory() as ArcadeDB printed it (MAXRAM), the GC's own max heap line, and the page cache limit ArcadeDB derives when arcadedb.maxPageRAM is unset (maxMemory / 4).
Env PAGE_MB: the arcadedb.maxPageRAM the runs set explicitly (pinned.sh); the page cache column then shows that value instead of maxMemory / 4."""
import os, re, sys
O = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
RUNS = [x.split(":") for x in (sys.argv[2] if len(sys.argv) > 2 else "S-serial.r1:1,G-g1.r1:1,S-serial:2,G-g1:2").split(",")]
GB = {"KB": 1 / 1048576, "MB": 1 / 1024, "GB": 1.0}

def shen_parse():  # loaded by path: python3 -I puts no script directory on sys.path; only reached for a Shenandoah log
    import importlib.util
    s = importlib.util.spec_from_file_location("shen_parse", os.path.join(os.path.dirname(os.path.abspath(__file__)), "shenandoah", "shen_parse.py"))
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m

def res(label):
    return {m.group(1): m.group(2) for m in re.finditer(r"^RESULT (\S+) (\S+)$", open(os.path.join(O, label + ".out")).read(), re.M)}

def gc(label, wall):
    t = open(os.path.join(O, label + ".log"), errors="replace").read(); r = {}
    m = re.search(r"MAXRAM=([0-9.]+)(KB|MB|GB)", t); r["maxram_gb"] = float(m.group(1)) * GB[m.group(2)] if m else None
    if "Using G1" in t:
        r["gc"] = "G1"; r["heap_max_mb"] = int(re.search(r"Heap Max Capacity: (\d+)M", t).group(1))
        p = [float(x) for x in re.findall(r"GC\(\d+\) Pause (?:Young|Full|Remark|Cleanup)[^\n]* (\d+(?:\.\d+)?)ms$", t, re.M)]
        r["young"] = len(re.findall(r"GC\(\d+\) Pause Young[^\n]*ms$", t, re.M)); r["mixed"] = len(re.findall(r"GC\(\d+\) Pause Young \(Mixed\)[^\n]*ms$", t, re.M))
        r["full"] = len(re.findall(r"GC\(\d+\) Pause Full[^\n]*ms$", t, re.M)); r["remark_cleanup"] = len(re.findall(r"GC\(\d+\) Pause (?:Remark|Cleanup)[^\n]*ms$", t, re.M))
        cyc = [float(x) for x in re.findall(r"GC\(\d+\) Concurrent Mark Cycle (\d+(?:\.\d+)?)ms", t)]
        r["conc_cycles"] = len(cyc); r["conc_s"] = sum(cyc) / 1000
        r["humongous_starts"] = len(re.findall(r"Pause Young \(Concurrent Start\) \(G1 Humongous Allocation\)[^\n]*ms$", t, re.M))
    elif "Using Shenandoah" in t or re.search(r"GC\(\d+\) Pause Init Mark", t):   # shenandoah/shen_parse.py (2026-10-26); Serial and G1 branches unchanged
        q = shen_parse().parse(t, wall); r["gc"] = "Shenandoah"; r["heap_max_mb"] = int(q["heap_max_mb"]); p = q["pause_list"]
        for k in ("cycles", "degenerated", "full", "cancelled", "conc_cycles", "conc_s"): r[k] = q[k]
    else:
        r["gc"] = "Serial"; r["heap_max_mb"] = int(re.search(r"Maximum heap size: (\d+)M", t).group(1))
        p = [float(x) for x in re.findall(r"GC\(\d+\) Pause (?:Incremental|Full) GC \(.+?\) [0-9.]+M->[0-9.]+M (\d+\.\d+)ms", t)]
        r["young"] = len(re.findall(r"GC\(\d+\) Pause Incremental GC", t)); r["full"] = len(re.findall(r"GC\(\d+\) Pause Full GC", t))
    r["pause_s"] = sum(p) / 1000; r["max_pause_ms"] = max(p); r["share"] = 100 * r["pause_s"] / wall
    return r

rows = []
for label, run in RUNS:
    x = res(label); w = float(x["write_wall_s_UNTIMED"]); g = gc(label, w)
    rows.append((label, run, w, x, g))
print("| GC | run | write wall s | STW pause s | STW share of write wall | max pause ms | collections | concurrent mark cycles (s) | RSS high-water MiB | cgroup peak MiB | maxMemory() | GC max heap | page cache (maxMemory/4) |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for label, run, w, x, g in rows:
    if g["gc"] == "Shenandoah":   # one GC cycle = init mark ... final update refs; concurrent seconds = sum of the 'Concurrent ...' phase times (no cycle line is logged)
        col = f"{g['cycles']} cycles, {g['degenerated']} degenerated, {g['full']} full, {g['cancelled']} cancelled"
        conc = f"{g['conc_cycles']} ({g['conc_s']:.1f} s of concurrent phases)"
    else:
        col = f"{g['young']} young, {g['full']} full" if g["gc"] == "Serial" else f"{g['young']} young ({g['mixed']} mixed), {g['full']} full, {g['remark_cleanup']} remark/cleanup"
        conc = "n/a" if g["gc"] == "Serial" else f"{g['conc_cycles']} ({g['conc_s']:.1f} s), {g['humongous_starts']} started by humongous allocation"
    mr = f"{g['maxram_gb']:.2f} GB"; pc = f"{os.environ['PAGE_MB']} MB (set)" if os.environ.get("PAGE_MB") else f"{g['maxram_gb'] * 1024 / 4:.0f} MB"
    print(f"| {g['gc']} | {run} | {w:.1f} | {g['pause_s']:.1f} | {g['share']:.1f}% | {g['max_pause_ms']:.0f} | {col} | {conc} | {x['rss_hwm_mib']} | {x['cgroup_memory_peak_mib']} | {mr} | {g['heap_max_mb']} MB | {pc} |")
by = {}
for label, run, w, x, g in rows: by.setdefault(run, {})[g["gc"]] = (w, x)
for run, d in sorted(by.items()):
    if "Serial" in d and "G1" in d:
        (ws, xs), (wg, xg) = d["Serial"], d["G1"]
        print(f"RATIO run {run}: G1/Serial write wall {wg / ws:.2f}, RSS high-water {float(xg['rss_hwm_mib']) / float(xs['rss_hwm_mib']):.2f}, cgroup peak {float(xg['cgroup_memory_peak_mib']) / float(xs['cgroup_memory_peak_mib']):.2f}")
    if "Serial" in d and "Shenandoah" in d:
        (ws, xs), (wh, xh) = d["Serial"], d["Shenandoah"]
        print(f"RATIO run {run}: Shenandoah/Serial write wall {wh / ws:.2f}, RSS high-water {float(xh['rss_hwm_mib']) / float(xs['rss_hwm_mib']):.2f}, cgroup peak {float(xh['cgroup_memory_peak_mib']) / float(xs['cgroup_memory_peak_mib']):.2f}")
