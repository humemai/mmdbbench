#!/usr/bin/env python3
"""REMOVE WHEN: the find-nearest-load-k-ab-laptop study is finished. dry_report.py [--write]: reads the UNTIMED dry run (dry/ab/<cell>.<arm>.<k>.{txt,meta}, shapes of dry.sh: SCALE 10), prints the dry table, the count `**N of 12 dry runs CHECK ok**` (what tools/release_gated.py reads)
and the scaled estimate of the real study; --write also writes dry-report.md and replaces the placeholders @@DRY@@ and @@ESTIMATE@@ of README.md (once). Nothing here is a timing claim: the dry run is on cores 14,15 under quiet_build."""
import datetime, glob, json, os, re, statistics, sys
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(H, "dry", "ab"); EXPECT = 12
arms = open(os.path.join(H, "dry", "arms.txt"), errors="replace").read() if os.path.exists(os.path.join(H, "dry", "arms.txt")) else ""
SC = int((re.search(r"SCALE (\d+)", arms) or [0, 10])[1]); NT_DRY, NT_FULL = max(200, 800 // SC), 800
rows = []
for t in sorted(glob.glob(f"{D}/*.txt")):
    p = os.path.basename(t)[:-4].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    cell, arm, k = p[0], p[1], int(p[2]); txt = open(t, errors="replace").read()
    meta = json.load(open(t[:-4] + ".meta")) if os.path.exists(t[:-4] + ".meta") else {}
    ok = bool(re.search(r"^CHECK ok " + cell + r"\s*$", txt, re.M)); v = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", txt, re.M)}
    f = re.search(r"^CHECK FAIL .*$", txt, re.M)
    rows.append((cell, arm, k, ok, meta.get("t1", 0) - meta.get("t0", 0), v, f.group(0)[:120] if f else "-"))
ok_n = sum(r[3] for r in rows)
L = [f"Dry run {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} (untimed, cores 14,15, through tools/quiet_build.sh, `NIGHT_DRY=1`, rounds 0..1, SCALE {SC}: N = {100000 // SC}, {NT_DRY} timed queries per block, equal explicit heaps; no claims).",
     f"**{ok_n} of {EXPECT} dry runs CHECK ok** (2 cells x 3 arms x 2 rounds; the run table has {len(rows)} runs).", "",
     "| cell | arm | round | CHECK ok | run s | build s | timed s | check s | failed CHECK |", "|---|---|---|---|---|---|---|---|---|"]
for cell, arm, k, ok, sec, v, f in rows:
    L.append(f"| {cell} | {arm} | {k} | {'yes' if ok else 'NO'} | {sec:.0f} | " + " | ".join("%.1f" % v[x] if x in v else "-" for x in ("phase_build_s", "phase_timed_s", "phase_check_s")) + f" | {f} |")
est, full = [], {}
for cell in ("sift128", "dbp1536"):
    rs = [r for r in rows if r[0] == cell and r[3]]
    if not rs: continue
    wall = statistics.median(r[4] for r in rs); b, tm, ck = (statistics.median(r[5].get(x, 0.0) for r in rs) for x in ("phase_build_s", "phase_timed_s", "phase_check_s"))
    over = max(wall - b - tm - ck, 0); full[cell] = over + b * SC + tm * NT_FULL / NT_DRY + ck
    est.append(f"- {cell}: dry run median {wall:.0f} s = overhead {over:.0f} s (JVM and uv start, data, database create) + load and build {b:.0f} s (x{SC}) + timed blocks {tm:.0f} s (x{NT_FULL / NT_DRY:.0f}) + reference check {ck:.0f} s (x1) -> full-shape run about {full[cell]:.0f} s (a model: build time grows faster than linearly with N, per-query time with the index size).")
if len(full) == 2:
    per_round = sum(3 * (full[c] + 30) for c in full); cap_round = sum(3 * (full[c] + 120) for c in full)
    typ, cap = per_round * 15 / 3600, cap_round * 31 / 3600
    est += ["", f"One round = 2 cells x 3 arms x (run + 30 s gate) = {per_round / 60:.0f} min. Typical = rounds 0..12 plus one +2 top-up = 15 rounds = {typ:.1f} h; cap = round 30 = 31 rounds with every gate at 120 s = {cap:.1f} h.", f"Estimate: {typ:.1f} h typical (cap {cap:.1f} h)."]
else: est += ["", "No complete cell in the dry run: the estimate could not be scaled (see the table)."]
print("\n".join(L)); print("\n".join(est))
if "--write" in sys.argv:
    open(os.path.join(H, "dry-report.md"), "w").write("\n".join(L) + "\n\n" + "\n".join(est) + "\n")
    rp = os.path.join(H, "README.md"); s = open(rp).read()
    s = s.replace("@@DRY@@", "\n".join(L)).replace("@@ESTIMATE@@", "Dry-run model (replaces the hand model above): " + "\n".join(est[-1:] if len(full) == 2 else est))
    open(rp, "w").write(s)
