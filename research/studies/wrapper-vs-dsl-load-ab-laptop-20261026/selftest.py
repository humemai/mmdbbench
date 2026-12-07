#!/usr/bin/env python3
"""REMOVE WHEN: the wrapper-vs-dsl-load-ab-laptop study is finished. selftest.py TMPDIR: plumbing test with SYNTHETIC rounds (no benchmark process, no database): writes fake OUT/ab/<unit>.<arm>.<k>.{txt,meta} for rounds 0..12 with chosen true ratios,
runs score.py on them (SCORE_NOISE=none) and dry_report.py on a fake dry.log/dry/, and prints both. The synthetic ratios are made up here to see every verdict branch (earns, redundant, close, capped arm); they say nothing about ArcadeDB."""
import json, os, random, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); T = os.path.abspath(sys.argv[1]); os.makedirs(T, exist_ok=True)
R = random.Random(1); ARMS = {"docs": "ABCDEZ", "graph": "ABCZ"}
RATIO = {("jvm", "docs"): dict(A=1, Z=1, B=1.6, C=4.0, D=1.4, E=0.9), ("native", "docs"): dict(A=1, Z=1, B=1.3, C=2.0, D=1.2, E=1.25),
         ("jvm", "graph"): dict(A=1, Z=1, B=3.0, C=1.0), ("native", "graph"): dict(A=1, Z=1, B=2.5, C=1.15)}
O = os.path.join(T, "out"); D = os.path.join(O, "ab"); os.makedirs(D, exist_ok=True); t0 = 1_000_000.0
for k in range(13):
    for w in ("jvm", "native"):
        for s in ("docs", "graph"):
            order = list(ARMS[s]); R.shuffle(order)
            for arm in order:
                full = 1000000 if s == "docs" else 500000; base = 50.0 if s == "docs" else 20.0; v = base * RATIO[(w, s)][arm] * R.lognormvariate(0, 0.02)
                capped = (w, s, arm) == ("jvm", "docs", "C"); rl = 250000 if capped else full; v_raw = v * rl / full
                txt = (f"\nRESULT total_s {v_raw:.6g} s\n\nRESULT gen_s 3 s\n\nRESULT lookup_s 0.2 s\n\nRESULT adj_s 0.1 s\n\nRESULT peak_rss_mib {1000 * (1 + 0.01 * R.random()):.6g} MiB\n\nRESULT db_bytes 123456789 B\n\n"
                       f"RESULT rows_loaded {rl} rows\n\nRESULT rows_total {full} rows\n\nRESULT jvm_heap_max_mib 15539 MiB\n\nCHECK ok {s}\n")
                open(f"{D}/{w}-{s}.{arm}.{k}.txt", "w").write(txt); json.dump({"t0": t0, "t1": t0 + v, "pkg_c": 50.0, "throttle_ms": 0}, open(f"{D}/{w}-{s}.{arm}.{k}.meta", "w")); t0 += v + 60
r = subprocess.run([sys.executable, "-B", f"{H}/score.py", O], env={**os.environ, "SCORE_NOISE": "none"}, capture_output=True, text=True); print(r.stdout[-3200:]); print("score rc", r.returncode, r.stderr[-500:])
DR = os.path.join(T, "dry"); os.makedirs(f"{DR}/ab", exist_ok=True); lines = ["12:00:00 dry run starts (idle wait 3 s at most)"]; clock = 12 * 3600
for k in (0, 1):
    for w in ("jvm", "native"):
        for s in ("docs", "graph"):
            for arm in ARMS[s]:
                dt = 10 + R.random() * 5; clock += int(dt)
                lines.append("%02d:%02d:%02d %s-%s %s round %d done" % (clock // 3600, clock % 3600 // 60, clock % 60, w, s, arm, k))
                open(f"{DR}/ab/{w}-{s}.{arm}.{k}.txt", "w").write(f"\nRESULT total_s {dt * 0.6:.4g} s\n\nRESULT lookup_s 0.05 s\n\nINFO {s} arm={arm} backend={w} heap_max_mib=2048\n\nCHECK ok {s}\n")
lines.append("quiet_build exit 0"); open(f"{T}/dry.log", "w").write("\n".join(lines) + "\n"); open(f"{T}/README.md", "w").write("x\n@@DRY@@\ny\n@@ESTIMATE@@\n")
r = subprocess.run([sys.executable, "-B", f"{H}/dry_report.py", "--write", "--readme", f"{T}/README.md", "--log", f"{T}/dry.log", "--dry", DR], capture_output=True, text=True); print(r.stdout[-1900:]); print("dry_report rc", r.returncode, r.stderr[-500:])
assert "@@" not in open(f"{T}/README.md").read()
