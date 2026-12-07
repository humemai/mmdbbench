#!/usr/bin/env python3
"""REMOVE WHEN: the engine-alloc-prs-ab-laptop-20261026 study is finished. dry_report.py DRYOUT [--fill]: reads the UNTIMED dry run (DRYOUT/ab/<family>.<arm>.<k>.{txt,meta}, shapes of dry.sh), writes DRYOUT/../dry-report.md
(the dry table and the scaled estimate) and with --fill replaces the placeholders @@DRY@@, @@EST@@, @@STATE@@ of README.md (once). Nothing here is a timing claim: the dry run is on cores 14,15 under quiet_build."""
import glob, json, os, re, statistics, sys, datetime
H = os.path.dirname(os.path.abspath(__file__)); O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
SHAPE = dict(base=300000, w1=60000, scans=1, look=30000)          # dry.sh defaults
FULL = dict(base=2000000, w1=300000, scans=3, look=500000)
FAC = {"setup_load_ms": FULL["base"] / SHAPE["base"], "w1_insert_ms": FULL["w1"] / SHAPE["w1"],
       "w2_scan_ms": FULL["scans"] * (FULL["base"] + FULL["w1"]) / (SHAPE["scans"] * (SHAPE["base"] + SHAPE["w1"])), "w3_lookup_ms": FULL["look"] / SHAPE["look"]}
rows, ok_n = [], 0
for t in sorted(glob.glob(f"{D}/*.txt")):
    p = os.path.basename(t)[:-4].split(".")
    if len(p) != 3: continue
    fam, arm, k = p[0], p[1], int(p[2]); txt = open(t, errors="replace").read()
    meta = json.load(open(t[:-4] + ".meta")) if os.path.exists(t[:-4] + ".meta") else {}
    ok = bool(re.search(r"^# exit 0\s*$", txt, re.M) and re.search(r"^CHECK ok lsmscan\s*$", txt, re.M)); ok_n += ok
    v = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", txt, re.M)}
    fails = re.findall(r"^CHECK part FAIL (.*)$", txt, re.M)
    rows.append((fam, arm, k, ok, (meta.get("t1", 0) - meta.get("t0", 0)), v, fails))
n = len(rows); date = datetime.date.today().isoformat()
L = [f"Dry run {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} (untimed, cores 14,15, through tools/quiet_build.sh, `NIGHT_DRY=1`, rounds 0..1, shapes base={SHAPE['base']} w1={SHAPE['w1']} scans={SHAPE['scans']} look={SHAPE['look']}; command `NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh`, output `dry/`, `dry.log`). No claim: the numbers below only show the plumbing and feed the estimate.", "",
     f"CHECK ok lsmscan printed in {ok_n} of {n} runs (2 families x 5 arms x 2 rounds = 20 expected).", "",
     "| family | arm | round | CHECK ok | run s | setup ms | W1 ms | W2 ms | W3 ms | failed CHECK parts |", "|---|---|---|---|---|---|---|---|---|---|"]
for fam, arm, k, ok, sec, v, fails in rows:
    L.append(f"| {fam} | {arm} | {k} | {'yes' if ok else 'NO'} | {sec:.0f} | " + " | ".join("%.0f" % v[x] if x in v else "-" for x in ("setup_load_ms", "w1_insert_ms", "w2_scan_ms", "w3_lookup_ms")) + f" | {'; '.join(fails)[:120] or '-'} |")
est = []
perfam = {}
for fam in ("g1", "ser"):
    rs = [r for r in rows if r[0] == fam and r[3]]
    if not rs: continue
    sec = statistics.median(r[4] for r in rs)
    ph = {x: statistics.median(r[5][x] for r in rs if x in r[5]) / 1000 for x in FAC if any(x in r[5] for r in rs)}
    over = max(sec - sum(ph.values()), 0)
    full = over + sum(ph[x] * FAC[x] for x in ph)
    perfam[fam] = (sec, over, full, ph)
    est.append(f"- {fam}: dry run median {sec:.0f} s = overhead {over:.0f} s (container start, javac, JVM start, DB create, compactions, gc) + phases " + ", ".join(f"{x[:-3]} {ph[x]:.1f} s x {FAC[x]:.1f}" for x in ph) + f" -> full-shape run about {full:.0f} s")
if len(perfam) == 2:
    gate = 30
    per_round = sum(5 * (perfam[f][2] + gate) for f in perfam)
    typ_rounds, cap_rounds = 13 + 2, 31
    typ, cap = per_round * typ_rounds / 3600, per_round * cap_rounds / 3600
    est += ["", f"One round = 2 families x 5 arms x (run + {gate} s gate/cool-down) = {per_round / 60:.0f} min. Typical = rounds 0..12 plus one +2 top-up = {typ_rounds} rounds x {per_round / 60:.0f} min = {typ:.1f} h; cap = round 30 = {cap_rounds} rounds = {cap:.1f} h.",
            f"Estimate: {typ:.1f} h typical (cap {cap:.1f} h). A model: the dry phases scaled by the work ratio (setup x{FAC['setup_load_ms']:.1f}, W1 x{FAC['w1_insert_ms']:.1f}, W2 x{FAC['w2_scan_ms']:.1f}, W3 x{FAC['w3_lookup_ms']:.1f}), the overhead kept constant; the dry run is on a loaded laptop (cores 14,15, other jobs), so the real run seconds are not these."]
    est_line = f"{typ:.1f} h typical (cap {cap:.1f} h)"
else:
    est += ["", "No complete family in the dry run: the estimate could not be scaled (see the table)."]; est_line = "not scaled (dry run incomplete)"
open(os.path.join(O, "..", "dry-report.md"), "w").write("\n".join(L) + "\n\n" + "\n".join(est) + "\n")
print("\n".join(L)); print("\n".join(est))
if "--fill" in sys.argv:
    rp = os.environ.get('README_TEST') or os.path.join(H, 'README.md'); s = open(rp).read()
    s = s.replace("@@DRY@@", "\n".join(L)).replace("@@STATE@@", f"Dry run done: CHECK ok lsmscan in {ok_n} of {n} runs." + ("" if ok_n == n and n == 20 else " NOT every run passed: see the table; do not queue before this is understood.")).replace("@@EST@@", "Pre-dry model (before the dry run, from the 10661 study's \"700k documents about 30-60 s\"): a run about 3 min, a round about 35 min, 15 rounds about 9 h, cap 31 rounds about 18 h.\n\nAfter the dry run:\n" + "\n".join(est))
    open(rp, "w").write(s)
