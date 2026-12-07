#!/usr/bin/env python3
"""REMOVE WHEN: the find-nearest-native-ab-laptop-20261103 study is finished. dry_report.py [OUTDIR ...] (default: dry-nd and dry-lz next to this file): reads OUTDIR/ab/*.txt of the dry runs and writes dry-report.md next to this file: CHECK ok per run (the run's
own checks: answers equal the statement path, the PATH proof, the hits equal lookup_by_rid, the read-only open leaves the database files unchanged), the DIGEST equal between A and B (and Z), every arm imported arcadedb from its own tree (INFO tree line and the path fnn.py printed: x/armA for A and Z, x/armB-<study> for B),
tree hash of B different from A (OUTDIR/wheel.txt), run seconds. The first bold span is the count release_gated.py reads (`N of M runs CHECK ok`, M = the runs the dry run should have made). Last line `DRY OK` or `DRY FAILED: ...`; exit 0 only on DRY OK."""
import glob, json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
OUTS = [os.path.abspath(a) for a in sys.argv[1:]] or [os.path.join(H, "dry-nd"), os.path.join(H, "dry-lz")]
NUNITS = {"nd": 10, "lz": 8}
bad, tables, n_ok, n_all, shas = [], [], 0, 0, []
for O in OUTS:
    study = os.path.basename(O).rsplit("-", 1)[-1]; D = os.path.join(O, "ab")
    wheel = open(os.path.join(O, "wheel.txt")).read() if os.path.exists(os.path.join(O, "wheel.txt")) else ""
    arms = (re.search(r"arms (\w+)", wheel) or [0, "ABZ"])[1]; sh = dict(re.findall(r"\b(treeA|treeB|wheel|so) ([0-9a-f]{64})", wheel))
    rounds = sorted({int(os.path.basename(f)[:-4].split(".")[2]) for f in glob.glob(f"{D}/*.txt") if len(os.path.basename(f).split(".")) == 4}) or [0, 1]
    n_all += NUNITS.get(study, 0) * len(arms) * 2
    if not sh: bad.append(f"{study}: no wheel.txt with the wheel, library and tree sha256 values in {O}")
    elif "treeA" not in sh or sh.get("treeB") in (None, sh.get("treeA")): bad.append(f"{study}: tree B has the same hash as tree A (one distinct tree per arm side is required)")
    shas.append((study, sh.get("treeA", "-"), sh.get("treeB", "-"), sh.get("so", "-")))
    runs = {}
    for f in sorted(glob.glob(f"{D}/*.txt")):
        p = os.path.basename(f)[:-4].split(".")
        if len(p) != 3: continue
        t = open(f, errors="replace").read(); mp = f[:-4] + ".meta"; meta = json.load(open(mp)) if os.path.exists(mp) else {}
        runs[(p[0], p[1], int(p[2]))] = (t, round(meta.get("t1", 0) - meta.get("t0", 0)))
    rows = []
    for (u, a, k), (t, secs) in sorted(runs.items()):
        ok = bool(re.search(r"^CHECK ok " + re.escape(u) + r"\s*$", t, re.M)); n_ok += ok
        if not ok: bad.append(f"{study} {u} {a} r{k}: " + (re.search(r"^CHECK FAIL .*$", t, re.M) or re.search(r"Traceback.*|.*Error.*", t) or [t[-200:]])[0][:200])
        want = "/x/armB-" + study + "/" if a == "B" else "/x/armA/"; fl = (re.search(r"^INFO .* file (\S+)", t, re.M) or [0, ""])[1]; tl = (re.search(r"^INFO tree (\S+)", t, re.M) or [0, ""])[1]
        if ok and (want not in fl or want not in tl + "/"): bad.append(f"{study} {u} {a} r{k}: tree line {tl or 'none'}, imported {fl or 'no file'}, expected paths under {want}")
        g = lambda pat: (re.search(pat, t, re.M) or [None, "-"])[1]
        rows.append((u, a, k, ok, g(r"^RESULT p50_ms (\S+)"), g(r"^RESULT p95_ms (\S+)"), (re.search(r"^PROOF \S+ \S+ (.*)$", t, re.M) or [None, "-"])[1], secs, g(r"dbfiles touched by the open \(metadata only, same size\): (.*)$")))
    cross = []
    for (u, a, k), (t, _) in sorted(runs.items()):
        if a != "A": continue
        da = re.search(r"^DIGEST \S+ (\w+)", t, re.M)
        for other in ("B", "Z"):
            if (u, other, k) not in runs: continue
            db_ = re.search(r"^DIGEST \S+ (\w+)", runs[(u, other, k)][0], re.M); same = bool(da and db_ and da.group(1) == db_.group(1))
            if not same: bad.append(f"{study} {u} r{k}: answers digest differs between A and {other}")
            cross.append((u, k, other, same))
    tables.append((study, rows, cross, rounds))
md = ["# Dry run (untimed, cores 14,15, NIGHT_DRY=1, SCALE 8: 200 timed calls per run, equal explicit 5 GiB heaps; no claims)", "",
      f"**{n_ok} of {n_all} runs CHECK ok**", "",
      "Every run also proves the path (nd: the float32 side buffer is taken by the PR wheel only; lz: the hit is lazy on the PR wheel only, no lookup for hit_id/hit_none) and that the read-only open leaves the database files unchanged.", "",
      "| sub-study | tree A hash | tree B hash | libarcadedb.so sha256 (same in every tree) |", "|---|---|---|---|"] + [f"| {s} | {m} | {p} | {so} |" for s, m, p, so in shas]
for study, rows, cross, rounds in tables:
    md += ["", f"## {study}", "", "| unit | arm | round | CHECK ok | run s | p50 ms (dry, not a claim) | p95 ms | db files touched | proof |", "|---|---|---|---|---|---|---|---|---|"]
    md += [f"| {u} | {a} | {k} | {'yes' if ok else 'NO'} | {secs} | {p50[:7]} | {p95[:7]} | {tc} | {pr} |" for u, a, k, ok, p50, p95, pr, secs, tc in rows]
    md += ["", "| unit | round | arm vs A | same answers digest |", "|---|---|---|---|"] + [f"| {u} | {k} | {o} | {'yes' if s else 'NO'} |" for u, k, o, s in cross]
last = "DRY OK" if not bad and n_all and n_ok == n_all else "DRY FAILED: " + "; ".join(bad[:5]) + ("" if n_ok == n_all else f"; {n_ok} of {n_all} runs CHECK ok")
md += ["", last]
open(os.path.join(H, "dry-report.md"), "w").write("\n".join(md) + "\n"); print("\n".join(md[:5])); print(last)
sys.exit(0 if last == "DRY OK" else 1)
