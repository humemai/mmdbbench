import glob, json, re, statistics as st, collections
cold = collections.defaultdict(list); runs = collections.defaultdict(list)
for f in sorted(glob.glob("out/*.log")):
    t = open(f, errors="replace").read()
    m = re.search(r"COLD ([\d.]+)", t)
    if m: cold[f.split("-")[1]].append(float(m.group(1)))
    m = re.search(r"NVRESULT (\{.*\})", t)
    if m:
        r = json.loads(m.group(1)); runs[(r["workload"], r["backend"])].append(r)
print("cold start s (n=%d/%d): " % (len(cold["jpype"]), len(cold["native"])) + ", ".join(f"{b} median {st.median(v):.3f} min {min(v):.3f} max {max(v):.3f}" for b, v in cold.items()))
print("cold ratio native/jpype %.3f" % (st.median(cold["native"]) / st.median(cold["jpype"])))
for wl in ("oltp", "sql", "graph"):
    for k in sorted(runs[(wl, "jpype")][0]):
        if not (k.endswith("_s") or k == "peak_rss_mb"): continue
        j = [r[k] for r in runs[(wl, "jpype")]]; n = [r[k] for r in runs[(wl, "native")]]
        print(f"{wl:6} {k:28} jpype {st.median(j):9.3f} {j}  native {st.median(n):9.3f} {n}  native/jpype {st.median(n)/st.median(j):.2f}")
    for k in sorted(runs[(wl, "jpype")][0]):
        if k.endswith("_chk") or k.startswith("chk"):
            j = {r[k] for r in runs[(wl, "jpype")]}; n = {r[k] for r in runs[(wl, "native")]}
            print("  check", k, "OK" if j == n else f"MISMATCH {j} {n}")
