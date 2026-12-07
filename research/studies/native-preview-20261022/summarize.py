#!/usr/bin/env python3
import glob, json, re, statistics as st, os
H = os.path.dirname(os.path.abspath(__file__)); M = {"C": {}, "V": {}}
def put(img, k, v): M[img].setdefault(k, []).append(v)
for f in sorted(glob.glob(H + "/measure-out/*.log")):
    n = os.path.basename(f)[:-4].split("-"); kind, img = n[0], n[1]; t = open(f, errors="replace").read()
    if kind == "vec":
        m = re.search(r"LOAD_S=([\d.]+) BUILD_S=([\d.]+) SEARCH_S=([\d.]+)", t)
        if m:
            for k, v in zip(("vec_load_s", "vec_build_s", "vec_search_s"), m.groups()): put(img, k, float(v))
    else:
        m = re.search(r"NVRESULT (\{.*\})", t)
        if m:
            for k, v in json.loads(m.group(1)).items():
                if k.endswith("_s") and not k.endswith("_chk"): put(img, f"{kind}_{k}", v)
lines = ["metric | compatibility (runs) | v3 (runs) | median ratio C/V", "---|---|---|---"]; worst = 0; over = []
for k in sorted(set(M["C"]) & set(M["V"])):
    c, v = M["C"][k], M["V"][k]; r = st.median(c) / st.median(v)
    lines.append(f"{k} | {', '.join(map(str, c))} | {', '.join(map(str, v))} | {r:.3f}")
    worst = max(worst, r)
    if r > 1.10: over.append(f"{k} {r:.2f}x")
lines.append(f"\nworst ratio {worst:.3f}; over 10%: {over if over else 'none'}")
print("\n".join(lines))
