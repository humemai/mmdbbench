import glob, re, statistics, hashlib, sys, os
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "q-out")
rows = {}
meta = {}
for f in sorted(glob.glob(base + "/jdk*-r*.txt")):
    n = os.path.basename(f)[:-4]
    jdk, eng, r = n.split("-")
    txt = open(f).read()
    m = re.search(r"A_p50_us=([\d.]+) A_p99_us=([\d.]+) A_alloc_p50_bytes=(\d+) B_p50_us=([\d.]+) B_p99_us=([\d.]+) B_alloc_p50_bytes=(\d+)", txt)
    s = re.search(r"answers_sha256=(\w+) stable_across_passes=(\w+)", txt)
    if not m:
        print("NO RESULT", n); continue
    rows.setdefault((jdk, eng), []).append(dict(r=r, A50=float(m[1]), A99=float(m[2]), Aal=int(m[3]), B50=float(m[4]), B99=float(m[5]), Bal=int(m[6]), sha=s[1], stable=s[2]))
    meta[jdk] = re.search(r"Runtime Environment (.*)", txt)[1]
print(meta)
def med(x): return statistics.median(x)
for jdk in ("jdk25", "jdk21"):
    print(f"--- {jdk}")
    for eng in ("before", "merge", "cur"):
        rs = rows[(jdk, eng)]
        print(f"{eng:7s} runs={len(rs)} A_p50 med={med([x['A50'] for x in rs]):.1f} (min {min(x['A50'] for x in rs):.1f}, max {max(x['A50'] for x in rs):.1f}) A_p99 med={med([x['A99'] for x in rs]):.1f} "
              f"A_alloc med={med([x['Aal'] for x in rs])} | B_p50 med={med([x['B50'] for x in rs]):.1f} B_alloc med={med([x['Bal'] for x in rs])} | "
              f"first-pass digests={len({x['sha'] for x in rs})} distinct, unstable runs={sum(x['stable']=='false' for x in rs)}")
    # paired ratio per round: merge/before and cur/before
    for eng in ("merge", "cur"):
        ratios = []
        for rb in rows[(jdk, "before")]:
            re_ = [x for x in rows[(jdk, eng)] if x["r"] == rb["r"]][0]
            ratios.append(re_["A50"] / rb["A50"])
        print(f"A_p50 {eng}/before per round: {[round(x,3) for x in ratios]} median {med(ratios):.3f}")
# answers: last pass dumps (round 1)
for jdk in ("jdk25", "jdk21"):
    d = {e: open(f"{base}/answers-{jdk}-{e}.txt").read().split("\n") for e in ("before", "merge", "cur")}
    for e in ("merge", "cur"):
        a, b = d["before"], d[e]
        diff = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
        diffA = [i for i in diff if a[i].startswith("A ")]
        diffB = [i for i in diff if a[i].startswith("B ")]
        print(f"{jdk} answers before vs {e}: lines={len(a)}/{len(b)} differ={len(diff)} (A lines {len(diffA)}, B lines {len(diffB)})")
        if diff[:1]:
            i = diff[0]; print("   first diff:", a[i][:160], "||", b[i][:160])
