#!/usr/bin/env python3
"""score_build.py OUTDIR AB.PY [NOISE.jsonl]: the build-time A/B (OUTDIR/BUILD/L1/ARM.build.K.{txt,meta}, N=BN vectors). B = each quantized arm, A = NONE; ratio > 1 = B slower; figures total_index_s (CREATE INDEX + build_graph_now),
create_index_s, build_graph_now_s; round 0 is dropped by ab.py. Verdict text is ab.py's own (needs >= 10 clean pairs in the README rule). stdlib."""
import json, os, re, subprocess, sys, tempfile
od, ab = sys.argv[1:3]; noise = sys.argv[3] if len(sys.argv) > 3 else None; d = os.path.join(od, "BUILD", "L1"); runs = {}
if not os.path.isdir(d): sys.exit("no BUILD results")
for fn in sorted(os.listdir(d)):
    m = re.match(r"^(\w+)\.build\.(\d+)\.txt$", fn)
    if not m: continue
    mp = os.path.join(d, fn[:-4] + ".meta")
    if not os.path.exists(mp): continue
    fig = {}; ok = False
    for l in open(os.path.join(d, fn), errors="replace"):
        if l.startswith("RESULT "): p = l.split(); fig[p[1]] = float(p[2])
        if l.startswith("CHECK ok"): ok = True
    meta = json.load(open(mp))
    if ok and meta.get("rc") == 0: runs.setdefault(m.group(1), {})[int(m.group(2))] = (fig, meta)
for arm in ("INT8", "BINARY", "PRODUCT"):
    if arm not in runs or "NONE" not in runs: continue
    for f in ("total_index_s", "create_index_s", "build_graph_now_s"):
        rows = []
        for k in sorted(set(runs[arm]) & set(runs["NONE"])):
            for lab, (fig, meta) in (("A", runs["NONE"][k]), ("B", runs[arm][k])):
                rows.append({"round": k, "arm": lab, "value": fig[f], "pkg_c": meta.get("pkg_c", 0), "throttle_ms": meta.get("throttle_ms", 0), "t0": meta["t0"], "t1": meta["t1"]})
        if not rows: continue
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as tf:
            for x in rows: tf.write(json.dumps(x) + "\n")
        o = subprocess.run([sys.executable, "-I", ab, tf.name] + (["--noise", noise] if noise and os.path.exists(noise) else []), capture_output=True, text=True).stdout; os.unlink(tf.name)
        mm = re.search(r"median ratio B vs A (\S+)\s+95% CI \[(\S+), (\S+)\]", o); vd = re.search(r"VERDICT: (.*)", o); cp = re.search(r"clean pairs (\d+)", o)
        print(f"build N={os.environ.get('BN', '?')} {arm}/NONE {f:18s} clean pairs {cp.group(1) if cp else '?':>2s}  median ratio {mm.group(1) if mm else None} CI {[mm.group(2), mm.group(3)] if mm else None}  {vd.group(1) if vd else '?'}")
