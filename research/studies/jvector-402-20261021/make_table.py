# REMOVE WHEN: the jvector 4.0.2 bump to ArcadeDB is decided (PR opened or dropped).
# make_table.py: parse out/<QUANT>.<arm>.txt (and out/rep2/...) RESULT lines into table.md. No typed numbers.
import re, sys, glob, os
base = os.path.dirname(os.path.abspath(__file__))
ARMS = [("u401", "4.0.1 (Panama)"), ("u402", "4.0.2 default (Highway)"), ("u402off", "4.0.2 native off (Panama)")]
def parse(path):
    d = {"search": {}}
    for line in open(path):
        if not line.startswith("RESULT"): continue
        m = re.match(r"RESULT search state=(\w+) ef=(\d+) recall10=([\d.]+) p50_ms=([\d.]+) p95_ms=([\d.]+) short=(\d+)", line)
        if m: d["search"][(m[1], int(m[2]))] = (m[3], m[4], m[5], m[6]); continue
        m = re.match(r"RESULT build load_s=([\d.]+) index_s=([\d.]+)", line)
        if m: d["build"] = m[2]
        m = re.match(r"RESULT reopen open_ms=([\d.]+)", line)
        if m: d["open"] = m[1]
        m = re.match(r"RESULT sparse recall10=([\d.]+)", line)
        if m: d["sparse"] = m[1]
        m = re.match(r"RESULT provider (\S+) floatvec (\S+)", line)
        if m: d["prov"] = m[1].split(".")[-1] + " / " + m[2].split(".")[-1]
    return d
out = []
for sub in ["", "rep2"]:
    files = glob.glob(os.path.join(base, "out", sub, "*.txt"))
    if not files: continue
    out.append(f"\n### run set: {'first' if not sub else sub}\n")
    out.append("| quant | jvector | provider / float vector | index build s | recall@10 ef50 | ef100 | ef200 | p50 ms ef50 | ef100 | ef200 | reopen recall ef100 | open ms | sparse recall |")
    out.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for q in ["NONE", "INT8"]:
        for arm, label in ARMS:
            p = os.path.join(base, "out", sub, f"{q}.{arm}.txt")
            if not os.path.exists(p): continue
            d = parse(p); s = d["search"]
            g = lambda st, ef, i: s.get((st, ef), ("-",) * 4)[i]
            out.append(f"| {q} | {label} | {d.get('prov','-')} | {d.get('build','-')} | {g('fresh',50,0)} | {g('fresh',100,0)} | {g('fresh',200,0)} | {g('fresh',50,1)} | {g('fresh',100,1)} | {g('fresh',200,1)} | {g('reopened',100,0)} | {d.get('open','-')} | {d.get('sparse','-')} |")
open(os.path.join(base, "table.md"), "w").write("\n".join(out) + "\n")
print("\n".join(out))

# build-time ratios (4.0.2 Highway / 4.0.1, 4.0.2 Highway / 4.0.2 native off, 4.0.2 off / 4.0.1) per run set
rat = ["\n### index build time ratios (indicative, 2 cpus, one sample per cell)\n", "| run set | quant | Highway vs 4.0.1 | Highway vs 4.0.2 off | 4.0.2 off vs 4.0.1 |", "|---|---|---|---|---|"]
for sub in ["", "rep2"]:
    for q in ["NONE", "INT8"]:
        ps = {a: os.path.join(base, "out", sub, f"{q}.{a}.txt") for a, _ in ARMS}
        if not all(os.path.exists(p) for p in ps.values()): continue
        b = {a: float(parse(p)["build"]) for a, p in ps.items()}
        rat.append(f"| {sub or 'first'} | {q} | {b['u402']/b['u401']:.2f}x | {b['u402']/b['u402off']:.2f}x | {b['u402off']/b['u401']:.2f}x |")
open(os.path.join(base, "table.md"), "a").write("\n".join(rat) + "\n")
print("\n".join(rat))
