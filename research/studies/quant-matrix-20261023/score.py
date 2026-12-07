#!/usr/bin/env python3
"""score.py RESDIR [--ab ab.py] [--noise noise-slice.jsonl]: scores the study (stdlib; runs on mini and on the laptop). Pre-declared rules are in README.md ('Verdict rules').
Per regime (IN/OUT), lane, target: runs are read from RESDIR/REGIME/LANE/ARM.TARGET.K.{txt,meta}. A run is INVALID (excluded, listed with the reason) if rc != 0, no `CHECK ok`, oom_kill > 0,
or its recall differs from the calibration recall of that arm/target (calib/settings-REGIME.json) by more than 0.005. Pairs: PRODUCT vs NONE, FUSED vs PRODUCT (PQTUNED vs NONE if run).
For every pair and figure the rounds where BOTH arms are valid go to tools/ab.py (B = the first arm of the pair name, A = the second; ratio >1 = B slower). Headline = p50_ms AND total_s must agree:
both 'B better' -> B FASTER; both 'B worse' -> B SLOWER; anything else -> NO DETECTABLE DIFFERENCE / MIXED. p95_ms, cold_p50_ms reported only."""
import json, os, re, statistics, subprocess, sys, tempfile
res = sys.argv[1]; args = sys.argv[2:]
ab = args[args.index("--ab") + 1] if "--ab" in args else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "ab.py")
noise = args[args.index("--noise") + 1] if "--noise" in args else None
PAIRS = [("ENC8", "NONE"), ("INT8", "NONE"), ("BINARY", "NONE"), ("PQ10", "NONE"), ("PQ30", "NONE"), ("PQ30", "PQ10")]
FIGS = ["p50_ms", "p99_ms", "p95_ms", "total_s", "cold_p50_ms"]
out = []; js = {}
def P(s=""): out.append(s)
def parse(txt):
    r = {"fig": {}, "info": {}, "ok": False}
    for l in open(txt, errors="replace"):
        if l.startswith("RESULT "):
            _, k, v, _u = l.split()[:4]; r["fig"][k] = float(v)
        elif l.startswith("INFO "): r["info"].update(dict(re.findall(r"(\w+)=(\S+)", l)))
        elif l.startswith("CHECK ok"): r["ok"] = True
        elif l.startswith("SKIP"): r["skip"] = True
    return r
for fn in ("fused-gate.txt", "captune.txt"):
    p = os.path.join(res, fn)
    if os.path.exists(p): P(f"== {fn}"); P(open(p).read().rstrip()); P()
caps = os.path.join(res, "caps.env")
status = open(caps).read().split("OUT_STATUS=")[1].split()[0] if os.path.exists(caps) and "OUT_STATUS=" in open(caps).read() else "unknown"
for regime in ("IN", "OUT"):
    rd = os.path.join(res, regime)
    if not os.path.isdir(rd): continue
    sp = os.path.join(res, "calib", "settings-IN.json"); settings = json.load(open(sp)) if os.path.exists(sp) else {}
    for lane in sorted(os.listdir(rd)):
        ld = os.path.join(rd, lane); runs = {}; invalid = []
        for fn in sorted(os.listdir(ld)):
            m = re.match(r"^(\w+)\.(0\.\d+)\.(\d+)\.txt$", fn)
            if not m: continue
            arm, tgt, k = m.group(1), m.group(2), int(m.group(3)); mp = os.path.join(ld, fn[:-4] + ".meta")
            if not os.path.exists(mp): continue
            meta = json.load(open(mp)); r = parse(os.path.join(ld, fn))
            if meta.get("skipped") or r.get("skip"): runs.setdefault((tgt, arm), {}); continue
            why = []
            if meta.get("rc", 0) != 0: why.append(f"rc={meta.get('rc')}")
            if not r["ok"]: why.append("no CHECK ok")
            if int(r["info"].get("oom_kill", 0) or 0) > 0: why.append("oom_kill")
            cal = (settings.get(tgt, {}) or {}).get(arm)
            if r["ok"] and cal and abs(r["fig"].get("recall_at_10", 0) - cal["recall"]) > 0.005: why.append(f"recall {r['fig'].get('recall_at_10'):.4f} vs calibration {cal['recall']:.4f}")
            if why: invalid.append((arm, tgt, k, "; ".join(why))); continue
            r["meta"] = meta; runs.setdefault((tgt, arm), {})[k] = r
        P(f"== {regime} lane {lane}" + (f"  (OUT regime status: {status})" if regime == "OUT" else ""))
        for (tgt, arm), rr in sorted(runs.items()):
            if not rr: P(f"  target {tgt} {arm:8s} skipped (no setting reaches the target, or fusedPQ gate not PASS)"); continue
            med = lambda f: statistics.median([r["fig"][f] for k, r in rr.items() if k > 0 and f in r["fig"]]) if any(k > 0 for k in rr) else float("nan")
            cal = (settings.get(tgt, {}) or {}).get(arm) or {}
            P(f"  target {tgt} {arm:8s} runs {len(rr):2d}  ef {cal.get('ef')} rerank {cal.get('rerank') or 'default'}  p50 {med('p50_ms'):8.3f} ms  p95 {med('p95_ms'):8.3f} ms  total {med('total_s'):7.3f} s  recall {med('recall_at_10'):.4f}  cold p50 {med('cold_p50_ms'):8.3f}  io {med('io_read_mb'):8.1f} MB  anon {statistics.median([float(r['info'].get('anon', 0)) for r in rr.values()]):.0f} MiB")
        for a, t, k, w in invalid: P(f"  INVALID {a} target {t} round {k}: {w}")
        for tgt in sorted({t for t, _ in runs}):
            for b, a in PAIRS:
                rb, ra = runs.get((tgt, b)), runs.get((tgt, a))
                if not rb or not ra: continue
                verdicts = {}
                for fig in FIGS:
                    rows = []
                    for k in sorted(set(rb) & set(ra)):
                        if fig not in rb[k]["fig"] or fig not in ra[k]["fig"]: continue
                        for lab, r in (("A", ra[k]), ("B", rb[k])):
                            m = r["meta"]; rows.append({"round": k, "arm": lab, "value": r["fig"][fig], "pkg_c": m.get("pkg_c", 0), "throttle_ms": m.get("throttle_ms", 0), "t0": m["t0"], "t1": m["t1"]})
                    if not rows: continue
                    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as tf:
                        for x in rows: tf.write(json.dumps(x) + "\n")
                    cmd = [sys.executable, "-I", ab, tf.name] + (["--noise", noise] if noise and os.path.exists(noise) else [])
                    o = subprocess.run(cmd, capture_output=True, text=True).stdout; os.unlink(tf.name)
                    mm = re.search(r"median ratio B vs A (\S+)\s+95% CI \[(\S+), (\S+)\]", o); vd = re.search(r"VERDICT: (.*)", o)
                    verdicts[fig] = {"ratio": mm.group(1) if mm else None, "ci": [mm.group(2), mm.group(3)] if mm else None, "verdict": vd.group(1) if vd else "?", "pairs": re.search(r"clean pairs (\d+)", o).group(1) if re.search(r"clean pairs (\d+)", o) else "0"}
                    P(f"  {tgt} {b}/{a} {fig:12s} clean pairs {verdicts[fig]['pairs']:>2s}  median ratio {verdicts[fig]['ratio']} CI {verdicts[fig]['ci']}  {verdicts[fig]['verdict']}")
                v1, v2 = verdicts.get("p50_ms", {}).get("verdict", "?"), verdicts.get("total_s", {}).get("verdict", "?")
                head = f"{b} FASTER than {a}" if v1.startswith("B better") and v2.startswith("B better") else f"{b} SLOWER than {a}" if v1.startswith("B worse") and v2.startswith("B worse") else "NO DETECTABLE DIFFERENCE / MIXED"
                P(f"  >>> {regime} target {tgt} {b}/{a}: {head}"); js[f"{regime}/{lane}/{tgt}/{b}/{a}"] = {"headline": head, "figures": verdicts}
        P()
open(os.path.join(res, "score.txt"), "w").write("\n".join(out) + "\n"); json.dump(js, open(os.path.join(res, "score.json"), "w"), indent=1); print("\n".join(out))
