import re, sys
txt = open(sys.argv[1]).read()
figs = {}
for m in re.finditer(r"== fig-BvA-(\S+)\n(?:.*\n)*?median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", txt):
    figs[m.group(1)] = (float(m.group(2)), float(m.group(3)), float(m.group(4)))
pairs = dict(re.findall(r"== fig-BvA-(\S+)\n(?:(?!==).*\n)*?.*?(\d+) clean pairs", txt))
print(f"figures: {len(figs)}")
time_figs = [f for f in figs if f.endswith("_ms")]
s1 = [f for f in time_figs if figs[f][1] > 1.05]
s2 = {f: figs.get(f) for f in ("large_docs_ms", "large_graph_ms", "large_total_ms")}
s2_fail = [f for f, v in s2.items() if v is None or v[2] > 1.05]
rss = [f for f in figs if f.startswith(("peak_rss_", "rss_open_"))]
s3 = [f for f in rss if figs[f][1] > 1.02]
wide = [f for f in figs if figs[f][2] - figs[f][1] > 0.10]
print("S1", "HOLDS" if not s1 else f"FAILS {s1}", f"({len(time_figs)} time figures)")
print("S2", "HOLDS" if not s2_fail else f"FAILS {s2_fail}", " ".join(f"{k} {v[0]:.3f} [{v[1]:.3f}, {v[2]:.3f}]" for k, v in s2.items() if v))
print("S3", "HOLDS" if not s3 else f"FAILS {s3}", f"({len(rss)} RSS figures)")
print("wide (> 0.10):", ", ".join(f"{f} {figs[f][1]:.3f}-{figs[f][2]:.3f}" for f in wide) or "none")
worst = sorted(figs.items(), key=lambda kv: -kv[1][2])[:5]
print("highest upper bounds:", ", ".join(f"{k} {v[0]:.3f} [{v[1]:.3f}, {v[2]:.3f}]" for k, v in worst))
