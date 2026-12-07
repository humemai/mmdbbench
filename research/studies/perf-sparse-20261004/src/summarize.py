"""Summarize the SparseHunt measurement set (out/A*.txt, out/B*.txt).

For each (lib, jdk): every op's p50 / p99 / mean from each pass (each already the median of 5 timed rounds), the
spread across passes, the within-JVM ratios that carry the claims, and pin against main per op.
Also checks each file's stamp: power profile, memory stall in the container, clocks.

    python summarize.py out
"""
import glob
import os
import re
import statistics
import sys

d = sys.argv[1]
res = {}      # (lib, jdk, op) -> list of (p50, p99, mean)
stamps = {}
for path in sorted(glob.glob(os.path.join(d, "A*.txt")) + glob.glob(os.path.join(d, "B*.txt"))):
    name = os.path.basename(path)[:-4]
    m = re.match(r"([AB]\d?)-(\w+?)-(?:(rescore0)-)?jdk(\d+)", name)
    if not m:
        continue
    kind, lib, variant, jdk = m.group(1)[0], m.group(2), m.group(3), m.group(4)
    key_lib = lib + ("-rescore0" if variant else "")
    txt = open(path).read()
    st = re.search(r"^# start .*", txt, re.M)
    stamps[name] = st.group(0) if st else "NO STAMP"
    stall = [int(x) for x in re.findall(r"memstall_us (\d+)", txt)]
    gcs = re.findall(r"gc (\d+) \((\d+) ms\)", txt)
    stamps[name + ":stall"] = (sum(stall), max(stall) if stall else None, len(stall))
    stamps[name + ":gc"] = (sum(int(a) for a, _ in gcs), sum(int(b) for _, b in gcs))
    for op, p50, p99, mean in re.findall(r"^RESULT (\w+)\s+p50\s+([\d.]+) ms\s+p99\s+([\d.]+) ms\s+mean\s+([\d.]+) ms", txt, re.M):
        res.setdefault((key_lib, jdk, op), []).append((float(p50), float(p99), float(mean)))

print("== run stamps")
for k, v in stamps.items():
    if ":" not in k:
        prof = re.search(r"powerprofile=(\S+)", v)
        clk = re.search(r"clk45_mean_mhz=(\S+) clk45_min_mhz=(\d+)", v)
        print(f"  {k:28s} profile {prof.group(1) if prof else '?'}  clk {clk.group(1) if clk else '?'} min {clk.group(2) if clk else '?'}"
              f"  container memstall_us total/max/rounds {stamps[k + ':stall']}  gc count/ms {stamps[k + ':gc']}")

libs = sorted({k[0] for k in res})
jdks = sorted({k[1] for k in res})
ops = []
for k in res:
    if k[2] not in ops:
        ops.append(k[2])


def med(lib, jdk, op, i):
    xs = res.get((lib, jdk, op))
    return statistics.median(x[i] for x in xs) if xs else None


def spread(lib, jdk, op, i):
    xs = res.get((lib, jdk, op))
    if not xs or len(xs) < 2:
        return ""
    v = [x[i] for x in xs]
    return f" [{min(v):.3f}-{max(v):.3f}]"


for jdk in jdks:
    for lib in libs:
        print(f"\n== {lib} jdk{jdk} (median over passes of each pass's median of 5 rounds; [range over passes])")
        for op in ops:
            if (lib, jdk, op) not in res:
                continue
            print(f"  {op:8s} p50 {med(lib, jdk, op, 0):8.3f}{spread(lib, jdk, op, 0):20s} p99 {med(lib, jdk, op, 1):8.3f}{spread(lib, jdk, op, 1):20s}"
                  f" mean {med(lib, jdk, op, 2):8.3f}  n={len(res[(lib, jdk, op)])}")

pairs = [("serial", "walk", "serial scorer / decode-walk of every posting"),
         ("bmw", "walk", "bare BmwScorer / decode-walk"),
         ("serial", "count", "serial scorer / countDim walk (public API)"),
         ("bmw", "taatcur", "bare BmwScorer / term-at-a-time on the same cursors"),
         ("serial", "taatcur", "serial scorer / term-at-a-time on the same cursors"),
         ("serial", "idx", "serial / adaptive split (2 cores)"),
         ("serial", "bmw", "engine serial path / bare BmwScorer (rescoring k=20, wrapper)"),
         ("lane", "rid", "lane SQL + bindings JSON / SQL reading @rid only"),
         ("rid", "idx", "SQL reading @rid / index topK"),
         ("walk", "taat", "decode-walk / in-memory accumulator"),
         ("serial", "taat", "serial scorer / in-memory accumulator"),
         ("idx", "taat", "adaptive scorer / in-memory accumulator")]
print("\n== within-JVM ratios (p50 / p99 / mean), each from the medians above")
for jdk in jdks:
    for lib in libs:
        for a, b, label in pairs:
            if (lib, jdk, a) in res and (lib, jdk, b) in res:
                r = [med(lib, jdk, a, i) / med(lib, jdk, b, i) for i in range(3)]
                print(f"  {lib:14s} jdk{jdk}  {label:62s} {r[0]:6.2f} {r[1]:6.2f} {r[2]:6.2f}")

print("\n== pin (oct) against main (98a1): main / pin, p50 / p99 / mean")
for jdk in jdks:
    for op in ops:
        if ("oct", jdk, op) in res and ("98a1", jdk, op) in res:
            r = [med("98a1", jdk, op, i) / med("oct", jdk, op, i) for i in range(3)]
            print(f"  jdk{jdk} {op:8s} {r[0]:6.2f} {r[1]:6.2f} {r[2]:6.2f}   (pin p50 {med('oct', jdk, op, 0):.3f}, main {med('98a1', jdk, op, 0):.3f})")
if any(k[0] == "98a1-rescore0" for k in res):
    print("\n== main with rescoring off / main at defaults (p50 / p99 / mean)")
    for jdk in jdks:
        for op in ("idx", "serial", "bmw", "lane"):
            if ("98a1-rescore0", jdk, op) in res and ("98a1", jdk, op) in res:
                r = [med("98a1-rescore0", jdk, op, i) / med("98a1", jdk, op, i) for i in range(3)]
                print(f"  jdk{jdk} {op:8s} {r[0]:6.2f} {r[1]:6.2f} {r[2]:6.2f}")
