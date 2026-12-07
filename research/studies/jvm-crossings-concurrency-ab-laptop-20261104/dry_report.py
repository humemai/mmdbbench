#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-crossings-concurrency-ab-laptop-20261104 study is finished. dry_report.py [OUTDIR] (default: dry next to this file): reads OUTDIR/cx.<arm>.<k>.txt of the dry run (rounds 0 and 1, arms A B Z) and writes dry-report.md next to this file:
CHECK ok per run (the run's own checks: the package came from the arm's tree, JVM backend, every unit ran, no thread error or wrong answer, a writer committed in every window that has one, the vertex count), the three units' RESULT rows all present (cut_t1_us, cut_t2_us, cut_t2_rd_us, cut_t2_wr_us, d1_t2_us, d1_t2_rd_us, d1_t2_wr_us),
cfg= of every RESULT row equal to the arm's (A and Z main, B new), the tree of every run (INFO arm tree= under x/armA for A and Z, under x/armB for B), and the tree hashes of A and B differ (OUTDIR/arms.txt). The first bold span is the count tools/release_gated.py reads (`N of M runs CHECK ok`, M = 6).
Last line `DRY OK` or `DRY FAILED: ...`; exit 0 only on DRY OK. Numbers in the report are dry (graph 2,000 vertices, 3 s windows), not claims."""
import os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
O = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(H, "dry")
ARMS = ["A", "B", "Z"]; CFG = {"A": "main", "Z": "main", "B": "new"}; ROUNDS = [0, 1]
FIGS = ["cut_t1_us", "cut_t2_us", "cut_t2_rd_us", "cut_t2_wr_us", "d1_t2_us", "d1_t2_rd_us", "d1_t2_wr_us"]
bad, rows, n_ok = [], [], 0
want_n = len(ARMS) * len(ROUNDS)
arms_txt = open(os.path.join(O, "arms.txt"), errors="replace").read() if os.path.exists(os.path.join(O, "arms.txt")) else ""
m = re.search(r"tree A \S+ sha (\w{64}); tree B \S+ sha (\w{64})", arms_txt)
if not m: bad.append("no arms.txt with the tree hashes")
elif m[1] == m[2]: bad.append("tree A and tree B have the same hash")
for k in ROUNDS:
    for a in ARMS:
        f = os.path.join(O, f"cx.{a}.{k}.txt")
        if not os.path.exists(f): bad.append(f"missing run {a} round {k}"); continue
        t = open(f, errors="replace").read()
        ok = bool(re.search(r"^CHECK ok crossings\s*$", t, re.M)); n_ok += ok
        if not ok: bad.append(f"{a} r{k}: " + (re.search(r"^CHECK FAIL .*$", t, re.M) or re.search(r"Traceback.*|.*Error.*", t) or [t[-200:]])[0][:200])
        have = set(re.findall(r"^RESULT (\w+) ", t, re.M))
        if ok and not set(FIGS) <= have: bad.append(f"{a} r{k}: missing figures {sorted(set(FIGS) - have)}")
        cfgs = set(re.findall(r"^RESULT \w+ \S+ \S+ cfg=(\S+)", t, re.M))
        if ok and cfgs != {CFG[a]}: bad.append(f"{a} r{k}: RESULT cfg {sorted(cfgs)} expected {CFG[a]}")
        want = "/x/armB/" if a == "B" else "/x/armA/"; tr = (re.search(r"^INFO arm tree=(\S+)", t, re.M) or [0, ""])[1]
        if ok and want not in tr: bad.append(f"{a} r{k}: imported {tr or 'no tree'}, expected under {want}")
        g = lambda pat: (re.search(pat, t, re.M) or [None, "-"])[1]
        rows.append((a, k, ok, g(r"^RESULT cut_t1_us (\S+)"), g(r"^RESULT cut_t2_us (\S+)"), g(r"^RESULT d1_t2_us (\S+)")))
md = ["# Dry run (untimed, cores 14,15, NIGHT_DRY=1, graph 2,000 vertices, 1 s warm-up, 3 s windows; no claims)", "", f"**{n_ok} of {want_n} runs CHECK ok**", "",
      "| arm | round | CHECK ok | cut_t1_us (dry) | cut_t2_us (dry) | d1_t2_us (dry) |", "|---|---|---|---|---|---|"]
md += [f"| {a} | {k} | {'yes' if ok else 'NO'} | {x[:7]} | {y[:7]} | {z[:7]} |" for a, k, ok, x, y, z in rows]
last = "DRY OK" if not bad and n_ok == want_n else "DRY FAILED: " + "; ".join(bad[:5]) + ("" if n_ok == want_n else f"; {n_ok} of {want_n} runs CHECK ok")
md += ["", last]
open(os.path.join(H, "dry-report.md"), "w").write("\n".join(md) + "\n"); print("\n".join(md[:4])); print(last)
sys.exit(0 if last == "DRY OK" else 1)
