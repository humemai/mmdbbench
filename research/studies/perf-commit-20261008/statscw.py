import re, glob, statistics as st
def parse(f):
    d = {}
    for l in open(f):
        m = re.match(r"RESULT (\S+)\s+records in page\s+(\d+) \| compressPage us per call: wall ([\d.]+) .*?CPU ([\d.]+) .*?\| commit\(\) us: wall ([\d.]+) .*?CPU ([\d.]+) .*?share|RESULT (\S+)\s+records in page\s+(\d+) \| compressPage us per call: wall ([\d.]+) \([\d.-]+\), CPU ([\d.]+) \([\d.-]+\) \| commit\(\) us: wall ([\d.]+) \([\d.-]+\), CPU ([\d.]+)", l)
        if m:
            g = [x for x in m.groups() if x is not None]
            d[g[0]] = [float(x) for x in g[1:]]  # records, pack wall, pack CPU, commit wall, commit CPU
    return d
def agg(v): return "%.2f (%.2f-%.2f)" % (st.median(v), min(v), max(v))
for jdk in (25, 21):
    R = {lib: [parse(f"out/cw-{lib}-jdk{jdk}-{i}.txt") for i in range(1, 8)] for lib in ("official", "main")}
    for lib in R:
        for t in ("Small", "Wide"):
            rs = [r[t] for r in R[lib] if t in r]
            sh = [r[2] / r[4] for r in rs]
            print(f"JDK{jdk} {lib:8s} {t:5s} n={len(rs)} records {rs[0][0]:.0f} | compressPage wall {agg([r[1] for r in rs])} CPU {agg([r[2] for r in rs])} | commit wall {agg([r[3] for r in rs])} CPU {agg([r[4] for r in rs])} | call/commit CPU {agg(sh)} | ns/record {st.median(r[2] for r in rs)*1e3/rs[0][0]:.2f}")
    for t in ("Small", "Wide"):
        q = [m[t][2] / o[t][2] for o, m in zip(R["official"], R["main"])]
        print(f"JDK{jdk} {t} compressPage CPU main/official per pair {agg(q)}")
