"""Summarize part 2 runs: per run, the peak cgroup anon inside each phase (0.25 s host samples between the phase
boundaries the Java side stamps), and at every boundary the heap mapping's RSS, RSS outside it, the page cache's RAM,
thread count, and the NMT committed categories that move. Then per (variant, lib, jdk) the p50 and range over the
kept runs. Writes out/summary.txt; `--run LABEL` prints one run in full."""
import glob
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("P2_OUT", "out"))
PHASES = ["start", "schema", "ingest_lineitem", "ingest_part", "index", "query_q1", "query_q6", "query_top_parts",
          "query_ship_mode", "query_by_month", "closed"]


def load_run(d):
    snaps, times = [], {}
    with open(os.path.join(d, "stdout.log")) as f:
        for line in f:
            if line.startswith("SNAP "):
                snaps.append(json.loads(line[5:]))
            elif line.startswith("TIME "):
                parts = line.split()
                times[parts[1]] = line.strip()
    samples = []
    sp = os.path.join(d, "samples.tsv")
    if os.path.exists(sp):
        with open(sp) as f:
            next(f)
            for line in f:
                t, anon, file_, cur = line.split()
                samples.append((int(t), int(anon) / 1048576, int(file_) / 1048576, int(cur) / 1048576))
    return snaps, times, samples


def heap_rss(s):
    m = re.search(r"rss ([0-9.]+) MiB", s["heap_mapping"])
    return float(m.group(1)) if m else None


def per_phase_peaks(snaps, samples):
    """Peak anon of the samples taken after the previous boundary and up to this one."""
    out = {}
    prev = 0
    for s in snaps:
        window = [a for (t, a, _, _) in samples if prev < t <= s["epoch_ms"]]
        out[s["phase"]] = max(window) if window else None
        prev = s["epoch_ms"]
    window = [a for (t, a, _, _) in samples if t > prev]
    out["after_closed"] = max(window) if window else None
    return out


def describe(label):
    d = os.path.join(OUT, label)
    snaps, times, samples = load_run(d)
    peaks = per_phase_peaks(snaps, samples)
    print(f"== {label}: overall peak anon {max(a for _, a, _, _ in samples):.0f} MiB over {len(samples)} samples")
    for k, v in times.items():
        print("  " + v)
    for s in snaps:
        nmt = s["nmt_committed_mib"]
        hr = heap_rss(s)
        print(f"  {s['phase']:16s} t={s['t_s']:7.1f}s peak-in-phase {peaks.get(s['phase']) or 0:7.0f}  anon {s['cg_anon_mib']:7.0f} "
              f"heap-rss {hr:7.0f} non-heap {s['rss_anon_mib'] - hr:6.0f}  pagecache {s.get('pagecache_ram_mib')} "
              f"threads {s['threads']} (peak {s['threads_peak']})  old/eden {s['pools_mib'].get('G1 Old Gen')} | "
              f"{s['pools_mib'].get('G1 Eden Space')}  NMT thread {nmt.get('Thread')} GC {nmt.get('GC')} "
              f"class {nmt.get('Class')} code {nmt.get('Code')} other {nmt.get('Other')} arena {nmt.get('Arena Chunk')} "
              f"compiler {nmt.get('Compiler')} internal {nmt.get('Internal')} metaspace {nmt.get('Metaspace')} "
              f"gc {s['gc']}")


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--run":
        describe(sys.argv[2])
        return
    runs = [json.loads(l) for l in open(os.path.join(OUT, "runs.jsonl"))]
    kept = {}
    for r in runs:
        kept[(r["variant"], r["lib"], r["jdk"], r["rep"])] = r
    groups = {}
    for (variant, lib, jdk, rep), r in sorted(kept.items()):
        label = os.path.basename(os.path.dirname(r["log"]))
        snaps, times, samples = load_run(os.path.join(OUT, label))
        if not samples or not snaps:
            continue
        peaks = per_phase_peaks(snaps, samples)
        by = {s["phase"]: s for s in snaps}
        row = {"label": label, "clean": r["clean"], "peak": max(a for _, a, _, _ in samples), "peaks": peaks,
               "heap_rss": {p: heap_rss(by[p]) for p in by}, "nonheap": {p: by[p]["rss_anon_mib"] - heap_rss(by[p]) for p in by},
               "pagecache": {p: by[p].get("pagecache_ram_mib") for p in by}, "threads_peak": by[snaps[-1]["phase"]]["threads_peak"],
               "times": times, "freq": r["freq_mhz_mean_0_3"], "temp": r["pkg_temp_max_c"]}
        groups.setdefault((variant, lib, jdk), []).append(row)
    lines = []
    for key, rows in sorted(groups.items()):
        pk = sorted(x["peak"] for x in rows)
        lines.append(f"{key}: n={len(rows)} peak anon p50 {statistics.median(pk):.0f} MiB (range {pk[0]:.0f}-{pk[-1]:.0f}) "
                     f"clean {sum(x['clean'] for x in rows)}/{len(rows)} threads_peak {[x['threads_peak'] for x in rows]}")
        for ph in PHASES[1:-1]:
            vals = [x["peaks"].get(ph) for x in rows if x["peaks"].get(ph) is not None]
            hr = [x["heap_rss"].get(ph) for x in rows if x["heap_rss"].get(ph) is not None]
            nh = [x["nonheap"].get(ph) for x in rows if x["nonheap"].get(ph) is not None]
            pc = [x["pagecache"].get(ph) for x in rows if x["pagecache"].get(ph) is not None]
            if vals:
                lines.append(f"    {ph:16s} peak-in-phase p50 {statistics.median(vals):6.0f}  at boundary: heap-rss p50 "
                             f"{statistics.median(hr):6.0f}  non-heap anon p50 {statistics.median(nh):5.0f}  "
                             f"pagecache p50 {statistics.median(pc):6.0f}")
        for t in ("ingest_lineitem", "index", "q1", "q6", "top_parts", "ship_mode", "by_month"):
            lines.append("    " + " || ".join(x["times"].get(t, "")[5:] for x in rows))
    text = "\n".join(lines)
    open(os.path.join(OUT, "summary.txt"), "w").write(text + "\n")
    print(text)


main()
