#!/usr/bin/env python3
"""REMOVE WHEN: the vecparam-107-ab-laptop study is finished. dry_report.py OUTDIR: reads OUTDIR/ab/*.txt of the dry run and writes dry-report.md (or the file named by argv 2) next to this file: CHECK ok per run, the proof lines (fast path taken on the head only; Java object / side buffer identical
between base and head for the controls), the ids digest equal between base and head, run seconds. Last line `DRY OK` or `DRY FAILED: ...`."""
import glob, json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
runs = {}
for f in sorted(glob.glob(f"{D}/*.txt")):
    p = os.path.basename(f)[:-4].split(".")
    if len(p) != 3: continue
    t = open(f, errors="replace").read(); mp = f[:-4] + ".meta"; meta = json.load(open(mp)) if os.path.exists(mp) else {}
    runs[(p[0], p[1], int(p[2]))] = (t, round(meta.get("t1", 0) - meta.get("t0", 0)))
bad = []; rows = []
for (u, a, k), (t, secs) in sorted(runs.items()):
    ok = bool(re.search(r"^CHECK ok " + re.escape(u) + r"\s*$", t, re.M))
    if not ok: bad.append(f"{u} {a} r{k}: " + (re.search(r"^CHECK FAIL .*$", t, re.M) or re.search(r"Traceback.*|.*Error.*", t) or [t[-200:]])[0][:200])
    g = lambda pat: (re.search(pat, t, re.M) or [None, "-"])[1]
    pr = (re.search(r"^PROOF \S+ \S+ (.*)$", t, re.M) or [None, ""])[1]
    summ = re.sub(r" values_sha256 \S+", "", pr)
    rows.append((u, a, k, ok, g(r"^RESULT p50_ms (\S+)"), g(r"^RESULT p95_ms (\S+)"), summ, secs, g(r"dbfiles unchanged (\w+)"), g(r"heap_max_mib (\d+)")))
n_ok = sum(1 for r in rows if r[3])
# cross-checks per (unit, round): digest of ids equal; controls' object digest equal
cross = []
for (u, a, k), (t, _) in sorted(runs.items()):
    if a != "A" or (u, "B", k) not in runs: continue
    tb = runs[(u, "B", k)][0]
    da, db_ = re.search(r"^DIGEST \S+ (\w+)", t, re.M), re.search(r"^DIGEST \S+ (\w+)", tb, re.M)
    sa, sb = re.search(r"values_sha256 (\S+)", t), re.search(r"values_sha256 (\S+)", tb)
    same_ids = bool(da and db_ and da.group(1) == db_.group(1)); same_obj = bool(sa and sb and sa.group(1) == sb.group(1))
    if not same_ids: bad.append(f"{u} r{k}: ids digest differs between base and head")
    cross.append((u, k, same_ids, same_obj))
md = ["# Dry run (untimed, cores 14,15, NIGHT_DRY=1, SCALE 8: 200 timed calls per run, equal explicit 5 GiB heaps; no claims)", "",
      f"{n_ok} of {len(rows)} runs have CHECK ok (every run also proves the path: the head takes the fast path for the treated forms only, the base never; the read-only open leaves the database files unchanged).", "",
      "| unit | arm | round | CHECK ok | run s | p50 ms (dry, not a claim) | p95 ms | db files unchanged | proof (spy on the real db.query call) |", "|---|---|---|---|---|---|---|---|---|"]
for u, a, k, ok, p50, p95, summ, secs, un, heap in rows:
    md.append(f"| {u} | {a} | {k} | {'yes' if ok else 'NO'} | {secs} | {p50[:7]} | {p95[:7]} | {un} | {summ} |")
md += ["", "| unit | round | same 10 ids base vs head | same Java object / side buffer base vs head (expected: yes for controls, no for treated forms whose buffer type changed) |", "|---|---|---|---|"]
for u, k, si, so in cross: md.append(f"| {u} | {k} | {'yes' if si else 'NO'} | {'yes' if so else 'no'} |")
heaps = sorted({r[9] for r in rows}); md += ["", f"maximum heaps seen (MiB): {', '.join(heaps)}.", ""]
last = "DRY OK" if not bad and rows and n_ok == len(rows) else "DRY FAILED: " + "; ".join(bad[:5]) + ("" if rows else " no runs")
md.append(last)
open(os.path.join(H, sys.argv[2] if len(sys.argv) > 2 else "dry-report.md"), "w").write("\n".join(md) + "\n"); print("\n".join(md[:4])); print(last)
sys.exit(0 if last == "DRY OK" else 1)
