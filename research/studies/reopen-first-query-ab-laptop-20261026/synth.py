#!/usr/bin/env python3
"""REMOVE WHEN: the reopen-first-query-ab-laptop study is finished. synth.py OUTDIR: writes SYNTHETIC rounds (no benchmark process ran) into OUTDIR/{out,dry,tpl-dry,dry.log}: out/ab/<unit>.<arm>.<k>.<rep>.{txt,meta} for rounds 0..13, side/heap.*, a fake dry run and README markers, to test score.py
(`SCORE_NOISE=none python3 -I score.py OUTDIR/out`) and dry_report.py (`--log OUTDIR/dry.log --dry OUTDIR/dry --manifest OUTDIR/tpl-dry/MANIFEST --readme OUTDIR/README.md`). Native values are 0.2x the JVM's with 3% noise; Z is native again."""
import json, os, random, sys
O = sys.argv[1]; rng = random.Random(5)
FIG = {"d1": ["open_s", "first_query_s", "q_med_s", "ready_s", "close_s", "peak_rss_mib"], "d4": ["open_s", "first_query_s", "q_med_s", "ready_s", "close_s", "peak_rss_mib", "vec_sql_med_s"], "d4w": ["open_s", "warm_up_s", "first_query_s", "q_med_s", "ready_s", "peak_rss_mib"]}
FIG["d2"] = FIG["d3"] = FIG["d1"]
BASE = {"open_s": 1.0, "first_query_s": 0.5, "q_med_s": 0.01, "ready_s": 1.6, "close_s": 0.2, "peak_rss_mib": 900, "vec_sql_med_s": 0.02, "warm_up_s": 3.0}
def wr(path, unit, arm, t0, fx):
    jvm = arm == "B"; lines = []
    for n in FIG[unit]: lines.append(f"\nRESULT {n} {BASE[n] * (1.0 if jvm else 0.2) * (1 + rng.gauss(0, 0.03)) * fx:.6g} s")
    lines.append(f"\nINFO unit={unit} arm={arm} backend={'jvm' if jvm else 'native'} heap_max_mib={15500 if jvm else 15565}.0 gc=x top1=100/101\n\nCHECK ok {unit}\nINFO exit_code=0")
    open(path + ".txt", "w").write("\n".join(lines) + "\n"); json.dump({"t0": t0, "t1": t0 + 20, "pkg_c": 60, "throttle_ms": 0}, open(path + ".meta", "w"))
for sub in ("out/ab", "out/side", "dry/ab", "dry/side", "tpl-dry"): os.makedirs(f"{O}/{sub}", exist_ok=True)
t = 1_900_000_000.0
for k in range(14):
    for u in FIG:
        for a in ("A", "B", "Z"):
            for r in range(3): wr(f"{O}/out/ab/{u}.{a}.{k}.{r}", u, a, t, 1.0); t += 60
open(f"{O}/out/units.txt", "w").write("d1 d2 d3 d4 d4w reps=3\n"); open(f"{O}/out/reps.txt", "w").write("3\n")
for a in ("A", "B"):
    for h in ("512m", "768m", "1g", "1536m", "2g", "3g"):
        for k in range(3):
            okk = not (a == "B" and h in ("512m", "768m"))
            open(f"{O}/out/side/heap.{a}.{h}.{k}.txt", "w").write(("\nRESULT first_query_s 1.5 s\nRESULT peak_rss_mib 1200 MiB\nCHECK ok d4\n" if okk else "Exception in thread main java.lang.OutOfMemoryError: Java heap space\n") + "INFO exit_code=%d\n" % (0 if okk else 1))
for u in FIG:
    for a in ("A", "B", "Z"):
        for k in (0, 1):
            for r in range(3): wr(f"{O}/dry/ab/{u}.{a}.{k}.{r}", u, a, t, 1.0)
for a in ("A", "B"):
    for h in ("512m", "768m", "1g", "1536m", "2g", "3g"): open(f"{O}/dry/side/heap.{a}.{h}.0.txt", "w").write("\nCHECK ok d4\nINFO exit_code=0\n")
L = ["10:00:00 dry run starts (idle wait 3 s at most)", "10:00:20 template d1 built in 5 s", "10:02:00 template d4 built in 60 s"]; sec = 10 * 3600 + 2 * 60
for k in (0, 1):
    for u in FIG:
        for a in "ABZ":
            for r in range(3):
                sec += 4 if a != "B" else 9; sec += {"d1": 0, "d2": 1, "d3": 1, "d4": 3, "d4w": 3}[u]; L.append("%02d:%02d:%02d %s %s round %d rep %d done" % (sec // 3600, sec // 60 % 60, sec % 60, u, a, k, r))
    if k == 0:
        for a in "BA":
            for h in ("512m", "768m", "1g", "1536m", "2g", "3g"): sec += 6; L.append("%02d:%02d:%02d sidecar heap %s %s round 0 done" % (sec // 3600, sec // 60 % 60, sec % 60, a, h))
L.append("quiet_build exit 0"); open(f"{O}/dry.log", "w").write("\n".join(L) + "\n")
open(f"{O}/tpl-dry/MANIFEST", "w").write("scale 50\nbuilder native x\nd1 aa 1 build_s=5\nd2 bb 1 build_s=9\nd3 cc 1 build_s=7\nd4 dd 1 build_s=60\n")
open(f"{O}/README.md", "w").write("# t\n@@DRY@@\n@@ESTIMATE@@\nend\n")
