#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-reader-crossings-ab-laptop-20261104 study is finished. dry_report.py [OUTDIR] (default: dry-r3 next to this file, the dry run of ab-r3; dry.sh passes its OUT explicitly): reads OUTDIR/bv.<arm>.<unit>.<k>.txt of the dry run and writes dry-report.md next to this file:
CHECK ok per run (the run's own checks: the package came from the arm's tree, every figure's output equals the generated values, the PATH proof: ReaderCalls readers on B, RowAccess.namesAndValues and no ReaderCalls on A and Z),
cfg= of every RESULT row equal to the arm's (A and Z main, B new), the tree of every run (INFO file= under x/armA for A and Z, under x/armB for B), and the tree hashes of A and B differ (OUTDIR/arms.txt). The first bold span is the count tools/release_gated.py reads (`N of M runs CHECK ok`,
M = rounds 0 and 1 x 3 arms x 4 units = 24). Last line `DRY OK` or `DRY FAILED: ...`; exit 0 only on DRY OK. Numbers in the report are dry (SCALE 0.1, 2 passes), not claims."""
import os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
O = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(H, "dry-r3")
UNITS = ["doc3", "doc12", "iter100", "iter10000"]; ARMS = ["A", "B", "Z"]; CFG = {"A": "main", "Z": "main", "B": "new"}; ROUNDS = [0, 1]
GATE = {"doc3": "doc_to_dict_us", "doc12": "doc_to_dict_us", "iter100": "iter_dict_us", "iter10000": "iter_dict_us"}
bad, rows, n_ok = [], [], 0
want_n = len(UNITS) * len(ARMS) * len(ROUNDS)
arms_txt = open(os.path.join(O, "arms.txt"), errors="replace").read() if os.path.exists(os.path.join(O, "arms.txt")) else ""
mc = re.search(r"^control figure: (\w+)", arms_txt, re.M); CTLFIG = mc[1] if mc else "json_list_us"
if not mc: bad.append("no `control figure:` line in arms.txt")
m = re.search(r"tree A \S+ sha (\w{64}); tree B \S+ sha (\w{64})", arms_txt)
if not m: bad.append("no arms.txt with the tree hashes")
elif m[1] == m[2]: bad.append("tree A and tree B have the same hash")
for k in ROUNDS:
    for u in UNITS:
        for a in ARMS:
            f = os.path.join(O, f"bv.{a}.{u}.{k}.txt")
            if not os.path.exists(f): bad.append(f"missing run {a} {u} round {k}"); continue
            t = open(f, errors="replace").read()
            ok = bool(re.search(r"^CHECK ok " + re.escape(u) + r"\s*$", t, re.M)); n_ok += ok
            if not ok: bad.append(f"{a} {u} r{k}: " + (re.search(r"^CHECK FAIL .*$", t, re.M) or re.search(r"Traceback.*|.*Error.*", t) or [t[-200:]])[0][:200])
            cfgs = set(re.findall(r"^RESULT \w+ \S+ \S+ cfg=(\S+)", t, re.M))
            if ok and cfgs != {CFG[a]}: bad.append(f"{a} {u} r{k}: RESULT cfg {sorted(cfgs)} expected {CFG[a]}")
            want = "/x/armB/" if a == "B" else "/x/armA/"; fl = (re.search(r"^INFO arm .* file=(\S+)", t, re.M) or [0, ""])[1]
            if ok and want not in fl: bad.append(f"{a} {u} r{k}: imported {fl or 'no file'}, expected under {want}")
            if ok and not re.search(r"^RESULT " + CTLFIG + r" ", t, re.M): bad.append(f"{a} {u} r{k}: no RESULT row for the control {CTLFIG}")
            g = lambda pat: (re.search(pat, t, re.M) or [None, "-"])[1]
            rows.append((u, a, k, ok, g(r"^RESULT " + GATE[u] + r" (\S+)"), g(r"^RESULT " + CTLFIG + r" (\S+)"), (re.findall(r"^PATH (\S+ cfg=\S+)", t, re.M) or ["-"])[0]))
md = ["# Dry run (untimed, cores 14,15, NIGHT_DRY=1, BV_SCALE 0.1, 2 timed passes; no claims)", "", f"**{n_ok} of {want_n} runs CHECK ok**", "",
      "| unit | arm | round | CHECK ok | gating figure (dry) | " + CTLFIG + " (dry) | PATH |", "|---|---|---|---|---|---|---|"]
md += [f"| {u} | {a} | {k} | {'yes' if ok else 'NO'} | {h[:7]} | {n[:7]} | {p} |" for u, a, k, ok, h, n, p in rows]
last = "DRY OK" if not bad and n_ok == want_n else "DRY FAILED: " + "; ".join(bad[:5]) + ("" if n_ok == want_n else f"; {n_ok} of {want_n} runs CHECK ok")
md += ["", last]
open(os.path.join(H, "dry-report.md"), "w").write("\n".join(md) + "\n"); print("\n".join(md[:4])); print(last)
sys.exit(0 if last == "DRY OK" else 1)
